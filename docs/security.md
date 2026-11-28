# Personal Cyber Academy — Security & Isolation Architecture

## 1. Threat Modeling & Cyber Lab Isolation

Teaching offensive security (penetration testing, exploit development, malware analysis) poses unique risks. Untrusted user payloads and potential privilege escalation must be strictly bounded.

```mermaid
graph TD
    subgraph Host ["Physical Node / Proxmox Server"]
        HostKernel["Host Kernel & Storage"]
        Firewall["Host nftables / eBPF Firewall"]
    end

    subgraph DMZ ["Isolated Lab Subnet (VLAN / Bridge)"]
        LabContainer1["Student A: Docker Lab (Unprivileged User)"]
        LabVM1["Student B: KVM/QEMU Micro-VM"]
    end

    subgraph Internal ["Internal App Network"]
        APIServer["FastAPI Application"]
        DBPostgres["PostgreSQL Database"]
        SecretVault["Secrets & Env Configuration"]
    end

    HostKernel --- Firewall
    Firewall --- DMZ
    Firewall --- Internal

    LabContainer1 -.->|BLOCKED by default| Internal
    LabVM1 -.->|BLOCKED by default| Internal
```

### Security Directives:
1. **Network Isolation**:
   - Container and VM labs reside on private, dedicated bridge networks with zero route access to the database (`172.x.x.x`), host network (`127.0.0.1`), or metadata services.
   - Inter-Container Communication (`icc: false`) prevents one student from snooping on or attacking another student's lab.
2. **Resource Constraints (cgroups v2)**:
   - CPU limits (e.g. max 1-2 vCPU per container/VM).
   - Memory limits (e.g. 512MB - 2GB RAM with hard swap caps).
   - PIDs limits to prevent fork bombs (`--pids-limit 100`).
   - Disk quota limits (e.g. 10GB persistent COW overlay max).
3. **Privilege De-escalation**:
   - Docker containers drop all capabilities except essentials (`--cap-drop=ALL --cap-add=CHOWN,SETUID,SETGID,NET_BIND_SERVICE`).
   - Rootless containers or dedicated unprivileged user inside container (`student:student`).
   - No access to Docker socket (`/var/run/docker.sock`) from within lab containers or the public API.
4. **Flag Security**:
   - Flags (e.g. `PCA{h4sh_v4lid_fl4g_123}`) are never delivered to the client browser in HTML/JSON.
   - Flags are stored either as bcrypt/argon2 hashes in the database or validated through stateless HMAC tokens.

---

## 2. Authentication, Passwords & Access Control

1. **Password Hashing**: Argon2id (`time_cost=3, memory_cost=65536, parallelism=4`).
2. **Token Security**:
   - Short-lived Access Tokens (15 min).
   - HttpOnly, Secure, SameSite=Strict Refresh Cookies.
   - Revocation list stored in Redis for instant invalidation on logout or security alert.
3. **Role-Based Access Control (RBAC)**:
   - Tiered permissions: `ADMIN`, `INSTRUCTOR`, `STUDENT`.
   - Granular resource checks: Access granted if user is Admin OR has active `Entitlement` for the course/roadmap/lab OR the content is marked `is_preview=True`.

---

## 3. Secret & Environment Management

- Strict separation of staging, development, and production credentials.
- Zero secrets committed to source control.
- All secrets ingested via environment variables validated at startup by Pydantic `BaseSettings`.
