# Personal Cyber Academy — Development Roadmap

## Phase Overview & Execution Strategy

Following the Master Blueprint guidelines, each phase must be executed sequentially, tested thoroughly, verified against acceptance criteria, and approved before progressing to the next.

| Phase | Title | Core Deliverables | Testing & Verification Strategy |
| :--- | :--- | :--- | :--- |
| **Phase 0** | **Project Analysis & Blueprint** | Architecture docs, ER diagram, API spec, Security model, Roadmap, `.env.example`. | Blueprint completeness check & repo baseline confirmation. |
| **Phase 1** | **Foundation** | Monorepo structure, Next.js 15+ App Router, FastAPI backend, PostgreSQL + Alembic, Redis, Docker Compose. | Healthcheck endpoints, database connection test, frontend build & Tailwind test. |
| **Phase 2** | **Authentication & RBAC** | Student/Instructor/Admin auth, Argon2, JWT refresh cycle, protected routes, UI login/register. | Auth unit tests, token expiry/refresh tests, role authorization tests. |
| **Phase 3** | **Dashboards & Design System** | Student Cyber Dashboard, Admin Dashboard, responsive sidebar/header, statistics cards, dark theme. | Component visual verification, mock data integration, responsive checks. |
| **Phase 4** | **Education System** | Course builder, module syllabus, lesson editor, markdown + video player, free lessons, student progress. | Course creation API tests, progress tracking tests, video authorization checks. |
| **Phase 5** | **Roadmap Engine** | Dynamic career paths (SOC, Pentest, WebSec), stages, topics, visual interactive roadmap graph, node progress. | Roadmap CRUD tests, progress percentage calculation tests. |
| **Phase 6** | **Lab Builder** | Visual & YAML/JSON lab creator, environment spec schema, tasks & flag validator, template library. | Schema validation tests, flag hash verification tests, immutable version tests. |
| **Phase 7** | **Docker Lab Engine** | Celery worker, Docker container lifecycle, isolated bridge networking, xterm.js WebSocket PTY gateway. | Container spin-up/teardown tests, terminal stream benchmark, resource limit tests. |
| **Phase 8** | **VM & SSH Infrastructure** | KVM/Proxmox integration, persistent disks, OpenSSH gateway proxy, dual-mode split/fullscreen workspace. | VM provisioning tests, SSH connection verification, reconnection tests. |
| **Phase 9** | **Advanced Laboratories** | Web Labs, Network Labs, multi-container CTF topologies, scoring engine. | Complex topology deployment tests, flag submission pipeline tests. |
| **Phase 10**| **Monetization & Entitlements** | Subscriptions, offline academy cohort mapping, course access control, payment provider abstraction. | Entitlement check tests, offline student bypass tests. |
| **Phase 11**| **Testing, Hardening & Deployment** | End-to-end integration tests, security audit, Prometheus/Grafana monitoring, production compose. | Load testing, penetration testing against lab worker, backup/restore test. |
