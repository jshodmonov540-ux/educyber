# Personal Cyber Academy — Architecture Blueprint

## 1. System Overview

**Personal Cyber Academy** is an enterprise-grade cybersecurity education platform designed as a **Modular Monolith**. It unites interactive course authoring, structured career roadmaps, hands-on virtual laboratories (Docker, KVM/Proxmox, Web, CTF), real-time web terminals (xterm.js + WebSocket), and dual persona workspaces (Student & Instructor/Admin).

```mermaid
graph TB
    subgraph ClientLayer ["Client Layer (Next.js 15+ App Router)"]
        UI_Student["Student Workspace (Dashboard, Labs, Roadmaps)"]
        UI_Admin["Admin/Instructor Studio (Course/Lab Builder, Stats)"]
        UI_Terminal["xterm.js Web Terminal & SSH Client Guide"]
    end

    subgraph Gateway ["Reverse Proxy & Edge"]
        Nginx["Nginx / Caddy Edge Gateway (TLS, Rate-Limiting, WS Proxy)"]
    end

    subgraph BackendApp ["FastAPI Modular Monolith Core"]
        AuthModule["Auth & RBAC Module"]
        CourseModule["Courses & Lessons Engine"]
        RoadmapModule["Cyber Roadmaps Engine"]
        ProgressModule["Progress & Assessment Tracking"]
        AccessModule["Subscription, Access & Entitlements"]
        LabManager["Lab Management & Session Controller"]
    end

    subgraph StorageLayer ["Persistence & Caching"]
        Postgres[("PostgreSQL 16 (Asyncpg, JSONB, Timescale/Audit)")]
        RedisCache[("Redis 7 (Sessions, Cache, Rate Limits)")]
        RedisQueue[("Redis Broker (Celery Tasks)")]
        S3Storage[("S3 / MinIO (Videos, HLS, PDFs, Lab Files)")]
    end

    subgraph LabWorkerSystem ["Isolated Lab Infrastructure"]
        CeleryWorker["Celery Orchestration Worker"]
        DockerWorker["Docker Daemon Worker (Sandboxed Bridge Net)"]
        KVMWorker["KVM / QEMU / Proxmox Worker (LXC / QEMU VMs)"]
        SSHGateway["OpenSSH Bastion / Gateway (ProxyJump / Port Forwarding)"]
        GuacGateway["Guacamole / WebRTC VNC/RDP Gateway (Optional VM Desktop)"]
    end

    UI_Student -->|HTTPS / REST| Nginx
    UI_Admin -->|HTTPS / REST| Nginx
    UI_Terminal -->|WSS (WebSocket)| Nginx

    Nginx -->|Proxy HTTP/WS| BackendApp

    BackendApp --> Postgres
    BackendApp --> RedisCache
    BackendApp --> RedisQueue
    BackendApp --> S3Storage

    BackendApp -->|Dispatches Lab Start/Stop Tasks| RedisQueue
    RedisQueue --> CeleryWorker
    CeleryWorker --> DockerWorker
    CeleryWorker --> KVMWorker

    UI_Terminal -->|WS Terminal Session| LabManager
    LabManager -->|Authorized PTY Stream| DockerWorker
    LabManager -->|Authorized PTY Stream| KVMWorker
    SSHGateway -->|Dedicated Port Forward| DockerWorker
    SSHGateway -->|Dedicated Port Forward| KVMWorker
```

---

## 2. Architectural Boundaries & Modularity

The application follows the **Modular Monolith** pattern:
- **Single Deployable Unit for Core Services**: FastAPI application containing strictly isolated domain modules.
- **Strict Module Boundaries**: Direct cross-domain table foreign keys are permitted, but cross-domain business logic must communicate via well-defined domain services/interfaces.
- **Isolated Lab Engine**: The lab orchestrator is physically decoupled from the public web server to ensure student lab environments can never compromise core application credentials or infrastructure.

### Monolith Domain Modules:
1. `auth`: JWT (access/refresh), Argon2 password hashing, 2FA, session revocation.
2. `users`: Profiles, RBAC roles (Student, Instructor, Admin), preferences.
3. `courses`: Courses, modules, lessons, course-level pricing, and previews.
4. `lessons`: Text markdown, video HLS links, downloadable materials, associated lab tasks.
5. `roadmaps`: Career paths (SOC, Pentest, DevSecOps), stages, topics, and node linkages.
6. `labs`: Laboratory definitions, visual/YAML schemas, tasks, flag validators, templates.
7. `lab_orchestrator`: Lifecycle dispatch (provision, start, pause, reset, destroy), node placement.
8. `progress`: Lesson completions, video watch time, quiz scoring, lab flag submissions.
9. `access`: Entitlements (free vs premium, individual course purchase, offline academy enrollment).
10. `offline_academy`: Cohort/group management, classroom attendance, offline student tracking.
11. `live_sessions`: Live streams, scheduled Zoom/Jitsi/WebRTC classes, calendar feeds.
12. `notifications`: In-app notification center, Telegram bots, email alerts.
13. `audit`: Immutable event logs for security auditing and grading validation.

---

## 3. Laboratory Execution Architecture

To guarantee cybersecurity safety:
1. **Never Run Untrusted Workloads on Main Server**: Docker containers and virtual machines run on dedicated worker hosts inside isolated private networks (e.g., bridge with `icc=false`, or isolated VLANs).
2. **Dual Access Mode**:
   - **In-Browser Web Terminal**: Frontend connects via WebSocket (`/ws/labs/{session_id}/terminal`) to FastAPI. FastAPI verifies user entitlement and session validity, then proxies raw bidirectional ANSI bytes to the worker container/VM PTY.
   - **External SSH Access**: An SSH Gateway daemon authenticates students using ephemeral SSH public keys or short-lived certificates, tunneling directly into the student's assigned container or VM.
3. **Session Lifecycle & Immutability**:
   - Labs are launched from immutable published versions (`lab_versions`).
   - Every student session receives a dedicated network namespace and isolated storage volume.
   - Automatic teardown and garbage collection triggered on session expiration.
