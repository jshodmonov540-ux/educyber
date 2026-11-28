# Personal Cyber Academy — Isolated Lab Engine

## Directory Purpose & Overview

The `lab-engine` subsystem is physically isolated from the main FastAPI monolithic backend and runs untrusted student lab environments under strict sandboxing.

### Subdirectories:
- `orchestrator/`: Celery task worker logic that handles node placement, provisioning, and automatic session cleanup.
- `docker-worker/`: Docker engine client managing unprivileged, isolated bridge network containers with strict cgroup limits (CPU/RAM/PIDs).
- `vm-worker/`: Proxmox / KVM driver managing micro-VMs, disk overlays, and snapshots.
- `web-lab-worker/`: Containerized vulnerable web application stacks (DVWA, OWASP Juice Shop, custom CTF challenges).
- `ssh-gateway/`: Ephemeral SSH bastion proxying student CLI terminals directly to their assigned container/VM port.
- `templates/`: Golden images and Docker Compose/YAML templates for lab challenges.
