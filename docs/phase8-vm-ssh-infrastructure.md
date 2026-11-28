# Phase 8 — VM & SSH Infrastructure Architecture

## 1. Overview
Phase 8 introduces scalable, isolated Virtual Machine (VM) lab infrastructure and a secure SSH WebSocket Gateway into the Personal Cyber Academy platform. Students can launch assigned virtual machines and interact directly through an in-browser xterm.js terminal.

```
+-----------------------------------------------------------------------+
|                         Frontend Browser                              |
|   +---------------------+               +-------------------------+   |
|   |   Lab Workspace     |               |   xterm.js Terminal     |   |
|   +----------+----------+               +------------+------------+   |
+--------------|---------------------------------------|----------------+
               | HTTPS REST                            | WSS (WebSocket)
               v                                       v
+------------------------------------+   +------------------------------+
|        FastAPI Backend             |   |      SSH Gateway Bridge      |
|  - Auth & RBAC (Student/Admin)     |   |  - One-time ticket auth      |
|  - VM Quota & Concurrency Checks   |   |  - Non-blocking Paramiko     |
|  - Lifecycle State Machine         |   |  - xterm PTY streaming       |
+------------------+-----------------+   +--------------+---------------+
                   |                                    |
                   | Internal Jobs                      | SSH (Port 22)
                   v                                    v
+------------------------------------+   +------------------------------+
|     VM Orchestration Engine        |   |    Target Virtual Machine    |
|  - Proxmox VE Provider (REST API)  |   |  - Isolated VLAN / bridge    |
|  - KVM / libvirt Provider          |   |  - Non-root student user     |
|  - Simulation Provider (Dev/Test)  |   |  - No DB/Redis access        |
+------------------------------------+   +------------------------------+
```

---

## 2. Hypervisor Provider Abstraction

The hypervisor layer is decoupled through the abstract base class `VMProvider`:
- **`ProxmoxVMProvider`**: Official Proxmox VE 8.x REST API (`/api2/json`), authenticated via least-privilege API Token (`PVEAPIToken=USER@REALM!TOKENID=UUID`). Clones VMs from golden base templates, manages QEMU guest agent networking, and streams real-time CPU/RAM/Disk metrics.
- **`KVMVMProvider`**: Interfaces with local Linux KVM / QEMU hypervisors using `libvirt`.
- **`SimulationVMProvider`**: High-fidelity in-memory provider for local development and testing. Guarantees that:
  - Simulated VM IDs are always prefixed with `sim-vm-`.
  - All responses carry `is_simulated = True` and `execution_mode = "SIMULATION"`.
  - Production environment (`APP_ENV=production`) strictly rejects simulation mode.

---

## 3. VM Lifecycle State Machine

11 explicit states and validated transitions:
- `PENDING` -> `PROVISIONING` -> `RUNNING`
- `RUNNING` -> `STOPPING` -> `STOPPED`
- `STOPPED` -> `STARTING` -> `RUNNING`
- `STOPPED` -> `RESTARTING` -> `RUNNING`
- `RUNNING` -> `EXPIRED` -> `TERMINATING` -> `TERMINATED`
- `FAILED` (re-provision or terminate)
- `TERMINATED` (terminal state; cannot transition out)

Illegal jumps (e.g. `PENDING` straight to `RUNNING`, or `TERMINATED` to `RUNNING`) are rejected with `InvalidStateTransitionError`.

---

## 4. Resource Profiles & Quotas

Configured in `vm_resource_profiles`:
- **Small (Default):** 1 vCPU, 1024 MB RAM, 10 GB Disk (Max 2 concurrent per student)
- **Medium:** 2 vCPU, 2048 MB RAM, 20 GB Disk (Max 2 concurrent per student)
- **Large:** 2 vCPU, 4096 MB RAM, 30 GB Disk (Max 1 concurrent per student)

Global Concurrency Limiter: Max 20 simultaneous active VMs per cluster (configurable via `MAX_GLOBAL_CONCURRENT_VMS`).

---

## 5. SSH Gateway & WebSocket Security

1. **Short-lived One-Time Ticket:**
   - Generated via cryptographically secure random token (`vmt_...`).
   - SHA-256 hash stored in `vm_access_tickets` with a 120-second TTL.
   - Bound strictly to `(user_id, vm_id)`.
   - Single-use: consumed and invalidated on WebSocket handshake. Replay attacks are rejected.
2. **Key Security:** Private SSH keys are never exposed to the frontend.
3. **PTY Resizing:** WebSocket accepts control frames `{"type": "resize", "cols": 100, "rows": 30}` to update terminal geometry.
4. **Network Restrictions:** VM networks are isolated on virtual bridges (`vmbr1`); student VMs cannot reach the database (port 5432) or Redis (port 6379).

---

## 6. Safe Configuration Reference (.env)

```env
# VM Infrastructure Mode
VM_MODE=AUTO                       # REAL_VM, SIMULATION, or AUTO
ALLOW_VM_SIMULATION=true           # Set false in production
VM_PROVIDER_TYPE=simulation        # proxmox, kvm, or simulation

# Proxmox VE (Production)
PROXMOX_HOST=pve1.cluster.internal
PROXMOX_PORT=8006
PROXMOX_USER=cyberacademy@pve
PROXMOX_TOKEN_NAME=automation
PROXMOX_TOKEN_VALUE=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
PROXMOX_VERIFY_SSL=true
PROXMOX_DEFAULT_NODE=pve1
PROXMOX_DEFAULT_STORAGE=local-lvm
PROXMOX_DEFAULT_BRIDGE=vmbr1

# Limits & Gateway
MAX_VMS_PER_STUDENT=2
MAX_GLOBAL_CONCURRENT_VMS=20
VM_WORKER_SECRET=internal-secure-vm-worker-secret-pca-2026
VM_TICKET_EXPIRE_SECONDS=120
```
