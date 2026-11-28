# Phase 9 — Advanced Labs Architecture & Reference

## 1. Overview
Phase 9 introduces realistic, multi-stage practical cybersecurity labs supporting 6 categories:
- `network_security` (Network Reconnaissance, Traffic Analysis, Firewall/Segmentation)
- `web_security` (Auth/AuthZ, SQLi, XSS, IDOR, Misconfiguration, File Upload)
- `linux_security` (Privilege Escalation, Permissions, SUID/SGID, Service/Log Analysis)
- `digital_forensics` (Log Investigation, Metadata, Timeline Reconstruction)
- `osint` (Synthetic/Authorized Dataset Investigation, Domain/Metadata Analysis)
- `active_directory` (Windows Domain Concepts, Enumeration, Misconfigurations)

## 2. Database Schema (`0010_advanced_labs_models`)
- `advanced_labs`: Lab metadata, category, difficulty, scenario, objectives, prerequisites, `environment_type` (`docker`, `vm`, `file_based`, `unavailable`), `linked_lab_id`, scoring rules.
- `advanced_lab_stages`: Ordered stages with `requires_previous_stage` and `stage_completion_bonus`.
- `advanced_lab_tasks`: Ordered tasks storing keyed HMAC-SHA256 `flag_hash` (plaintext flags are never stored or returned to students).
- `advanced_lab_hints`: Progressive hints with `point_penalty` and `requires_previous_hint`.
- `advanced_lab_progress`: Per-user progress, score, status, and linked `lab_session_id` / `vm_id`.
- `advanced_lab_attempts`, `advanced_lab_hint_unlocks`, `advanced_lab_task_completions`: Audit trail with DB unique constraints preventing duplicate scoring or double hint penalties.

## 3. API Endpoints
- **Student / Catalog (`/api/v1/advanced-labs`)**:
  - `GET /` — List active labs with category/difficulty/search filters.
  - `GET /{slug_or_id}` — Detailed lab view with stage/task progression and unlocked hints.
  - `POST /{lab_id}/start` — Starts/resumes isolated environment (`DockerLabEngineService`, `VMLabEngineService`, `file_based`, or `UNAVAILABLE`).
  - `POST /{lab_id}/tasks/{task_id}/submit` — Backend HMAC-SHA256 flag validation, rate-limited & transaction-safe.
  - `POST /{lab_id}/hints/{hint_id}/unlock` — Unlocks hint with single-charge penalty.
  - `GET /{lab_id}/result` — Final score and completion summary.
- **Admin / Instructor (`/api/v1/admin/advanced-labs`)**:
  - `GET /` — List all labs (including inactive).
  - `POST /` — Create multi-stage advanced lab.
  - `PATCH /{lab_id}/status` — Activate/deactivate lab.
  - `GET /{lab_id}/preview` — Full preview without progression locks.

## 4. Security, Rate Limiting & HMAC Key Rotation
- **Shared Redis Rate Limiter:** `FlagSubmissionRateLimiter` uses an atomic Redis Lua script (`INCR` + `EXPIRE`) keyed by `adv_lab:flag_rl:{user_id}:{task_id}` (10 submissions / 60s across all workers). It is **explicitly fail-closed** (HTTP `503`) if Redis is unavailable.
- **HMAC Key Rotation:** Flags are hashed with `FLAG_HMAC_SECRET`. During key rotation:
  1. Copy current `FLAG_HMAC_SECRET` into `FLAG_HMAC_PREVIOUS_SECRET`.
  2. Set the new secret in `FLAG_HMAC_SECRET`.
  3. Existing flags continue validating against `FLAG_HMAC_PREVIOUS_SECRET`, while all newly created/updated flags use the new `FLAG_HMAC_SECRET`.
  4. Once all legacy flags are rotated, clear `FLAG_HMAC_PREVIOUS_SECRET`.
- Categories requiring unavailable infrastructure (e.g., Windows Active Directory Domain Controllers when no AD hypervisor pool is configured) explicitly report `execution_status="UNAVAILABLE"` rather than simulating fake Windows domain execution.
