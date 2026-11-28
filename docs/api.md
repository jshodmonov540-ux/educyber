# Personal Cyber Academy — API & Protocol Specifications

## 1. REST API Conventions

### Base URL
`/api/v1`

### Standard Response Envelope
All JSON responses follow a uniform envelope format:

```json
{
  "success": true,
  "data": { ... },
  "message": "Optional human-readable notification",
  "meta": {
    "page": 1,
    "limit": 20,
    "total": 142,
    "total_pages": 8
  }
}
```

### Standard Error Envelope
HTTP 4xx / 5xx responses:

```json
{
  "success": false,
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested lab session does not exist or has expired.",
    "details": []
  }
}
```

---

## 2. Authentication & Authorization Headers

- **Header**: `Authorization: Bearer <JWT_ACCESS_TOKEN>`
- **Token Expiry**:
  - Access Token: 15 minutes (stateless JWT containing `sub`, `role`, `session_ver`).
  - Refresh Token: 7 days (stored securely in HttpOnly cookie and verified against Redis/Postgres revocation table).
- **RBAC Enforcement**:
  - `RequireRole("admin")`
  - `RequireRole("instructor")`
  - `RequireRole("student")`
- **Resource Entitlement Checks**:
  - Evaluated dynamically via `EntitlementService` checking database entitlements, free previews, or active offline memberships.

---

## 3. Core Endpoint Groups

### Authentication (`/api/v1/auth`)
- `POST /register` — Register student account
- `POST /login` — Login and receive tokens
- `POST /refresh` — Refresh access token via HttpOnly cookie
- `POST /logout` — Invalidate session in Redis
- `GET /me` — Current authenticated user profile & permissions

### Courses & Lessons (`/api/v1/courses`)
- `GET /` — Browse published courses (filterable by category, difficulty, access)
- `GET /{slug}` — Course details, module syllabus, preview markers
- `GET /{slug}/lessons/{lesson_slug}` — Lesson details, text, video URL (signed for authorized users), lab links
- `POST /{slug}/lessons/{lesson_id}/complete` — Mark lesson progress

### Roadmaps (`/api/v1/roadmaps`)
- `GET /` — List cyber roadmaps (SOC Analyst, Pentest, Network Sec, etc.)
- `GET /{slug}` — Full tree with stages, topics, linked courses/labs, and student progress percentages

### Lab Management (`/api/v1/labs`)
- `GET /` — Public/Student list of laboratories
- `GET /{slug}` — Lab overview, requirements, points, difficulty
- `POST /{slug}/launch` — Request a lab instance (creates `lab_session`, queues provisioning job)
- `GET /sessions/{session_id}` — Query status of active container or VM
- `POST /sessions/{session_id}/stop` — Stop session and calculate final points
- `POST /sessions/{session_id}/reset` — Reset VM/container back to clean template snapshot
- `POST /sessions/{session_id}/submit-flag` — Submit task flag (`PCA{...}`) for real-time validation

### Admin Studio (`/api/v1/admin`)
- `GET /overview` — Metrics (active students, active VMs, completions, revenue)
- `POST /courses` — Create course
- `PUT /courses/{id}` — Edit course metadata & access rules
- `POST /courses/{id}/modules` — Create syllabus module
- `POST /modules/{id}/lessons` — Create lesson
- `POST /labs` — Create laboratory (supports both visual form and raw YAML payload)
- `GET /labs/sessions/active` — Real-time monitor of running student VMs/containers
- `POST /labs/sessions/{id}/terminate` — Force kill rogue student lab

---

## 4. Real-Time Protocols

### 1. Web Terminal WebSocket
- **Endpoint**: `/api/v1/ws/labs/{session_id}/terminal`
- **Auth**: Query param `?token=<access_token>` or cookie handshake.
- **Protocol**: Raw binary/UTF-8 PTY protocol compatible with `xterm.js`.
  - Client sends: `{ "type": "stdin", "data": "ls -la\n" }` or raw terminal input.
  - Client sends: `{ "type": "resize", "cols": 120, "rows": 30 }`
  - Server sends: `{ "type": "stdout", "data": "\u001b[32m...output...\u001b[0m" }`
  - Server sends: `{ "type": "status", "state": "connected" | "disconnected" }`

### 2. Lab Session Status WebSocket
- **Endpoint**: `/api/v1/ws/labs/{session_id}/status`
- Emits lifecycle events: `PROVISIONING` -> `STARTING_NETWORK` -> `READY` -> `EXPIRED`.
