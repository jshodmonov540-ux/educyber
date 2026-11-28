# Personal Cyber Academy — Database Schema & Data Models

## 1. Relational Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : has
    USERS ||--o{ ENROLLMENTS : possesses
    USERS ||--o{ LAB_SESSIONS : launches
    USERS ||--o{ LAB_SUBMISSIONS : submits
    USERS ||--o{ STUDENT_PROGRESS : tracks
    USERS ||--o{ ENTITLEMENTS : holds
    USERS ||--o{ NOTIFICATIONS : receives

    COURSES ||--o{ MODULES : contains
    COURSES ||--o{ ENROLLMENTS : receives
    MODULES ||--o{ LESSONS : contains
    LESSONS ||--o{ LESSON_MATERIALS : includes
    LESSONS ||--o{ STUDENT_PROGRESS : records
    LESSONS ||--o{ LABS : links_to

    ROADMAPS ||--o{ ROADMAP_STAGES : divides_into
    ROADMAP_STAGES ||--o{ ROADMAP_TOPICS : contains
    ROADMAP_TOPICS ||--o{ ROADMAP_RESOURCES : links

    LABS ||--o{ LAB_VERSIONS : versions
    LAB_VERSIONS ||--o{ LAB_TASKS : contains
    LAB_TASKS ||--o{ LAB_HINTS : provides
    LAB_VERSIONS ||--o{ LAB_SESSIONS : instantiates
    LAB_SESSIONS ||--o{ LAB_SUBMISSIONS : validates

    OFFLINE_GROUPS ||--o{ OFFLINE_STUDENTS : enrolls
    USERS ||--o{ OFFLINE_STUDENTS : maps_to

    USERS {
        uuid id PK
        string email UK
        string hashed_password
        string full_name
        enum role "student, instructor, admin"
        boolean is_active
        boolean is_verified
        string avatar_url
        jsonb preferences
        timestamp created_at
        timestamp updated_at
    }

    COURSES {
        uuid id PK
        string slug UK
        string title
        text description
        string cover_image_url
        string category
        enum difficulty "beginner, intermediate, advanced"
        integer estimated_hours
        enum access_type "free, premium, mixed"
        boolean is_published
        uuid created_by FK
        timestamp created_at
    }

    MODULES {
        uuid id PK
        uuid course_id FK
        string title
        text description
        integer order_index
        timestamp created_at
    }

    LESSONS {
        uuid id PK
        uuid module_id FK
        string title
        string slug
        enum lesson_type "video, text, lab, quiz"
        text content_markdown
        string video_url
        integer duration_minutes
        boolean is_preview
        integer order_index
        uuid lab_id FK
        timestamp created_at
    }

    LABS {
        uuid id PK
        string slug UK
        string title
        text description
        enum lab_type "file, docker, vm, web, network, ctf"
        enum difficulty "easy, medium, hard, insane"
        integer estimated_time_minutes
        boolean is_published
        uuid current_version_id
        timestamp created_at
    }

    LAB_VERSIONS {
        uuid id PK
        uuid lab_id FK
        integer version_number
        jsonb environment_spec
        jsonb resource_limits
        boolean is_active
        timestamp created_at
    }

    LAB_TASKS {
        uuid id PK
        uuid lab_version_id FK
        integer task_number
        string title
        text instructions
        string flag_hash
        integer points
        timestamp created_at
    }

    LAB_SESSIONS {
        uuid id PK
        uuid user_id FK
        uuid lab_version_id FK
        enum status "provisioning, running, stopped, expired, failed"
        string container_or_vm_id
        string ip_address
        integer port
        jsonb connection_details
        timestamp expires_at
        timestamp created_at
    }

    LAB_SUBMISSIONS {
        uuid id PK
        uuid session_id FK
        uuid task_id FK
        uuid user_id FK
        string submitted_flag
        boolean is_correct
        timestamp submitted_at
    }

    ROADMAPS {
        uuid id PK
        string slug UK
        string title
        text description
        string icon
        boolean is_published
        timestamp created_at
    }

    ROADMAP_STAGES {
        uuid id PK
        uuid roadmap_id FK
        string title
        integer order_index
    }

    ROADMAP_TOPICS {
        uuid id PK
        uuid stage_id FK
        string title
        integer order_index
        jsonb linked_resources
    }

    ENTITLEMENTS {
        uuid id PK
        uuid user_id FK
        enum entitlement_type "course, roadmap, all_access, offline_group"
        uuid target_resource_id
        timestamp valid_until
        timestamp created_at
    }

    STUDENT_PROGRESS {
        uuid id PK
        uuid user_id FK
        uuid lesson_id FK
        boolean is_completed
        integer watch_duration_seconds
        timestamp completed_at
    }
```

---

## 2. Indexing and Optimization Strategy

- **Foreign Keys**: Index on all foreign keys (`user_id`, `course_id`, `module_id`, `lab_id`, etc.) to prevent table scans on joins.
- **Slug Lookups**: Unique B-tree indexes on `courses.slug`, `lessons.slug`, `roadmaps.slug`, `labs.slug`.
- **User Queries**: Unique index on `users.email`, index on `users.role` and `users.is_active`.
- **Session Cleanup**: Compound index on `lab_sessions (status, expires_at)` to support sub-millisecond cron queries for garbage collection.
- **Progress Tracking**: Compound unique index on `student_progress (user_id, lesson_id)` and `lab_submissions (session_id, task_id)`.
- **Immutable Lab Versions**: Lab sessions reference `lab_version_id` rather than mutable `lab_id`, ensuring historical lab results remain strictly reproducible.
