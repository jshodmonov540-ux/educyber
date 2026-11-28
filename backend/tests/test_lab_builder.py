import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.services.lab_service import LabService


async def create_user(db: AsyncSession, email: str, role: UserRole, full_name: str) -> User:
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password("LabBuilder123!"),
        role=role,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def get_token(client: TestClient, email: str) -> str:
    res = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "LabBuilder123!"
    })
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def make_sample_config(lab_type: str, slug: str, title: str) -> dict:
    env_configs = {
        "file_based": {
            "type": "file_based",
            "files": [
                {"name": "evidence.log", "description": "Auth log", "size_mb": 2.0, "mime_type": "text/plain", "allow_download": True}
            ]
        },
        "docker": {
            "type": "docker",
            "image": "cyberacademy/pentest-box:latest",
            "exposed_ports": [80, 8080],
            "environment_variables": {"DEBUG": "false"},
            "timeout_minutes": 60,
            "cleanup_policy": "delete_on_stop"
        },
        "vm": {
            "type": "vm",
            "template_ref": "debian-12-hardened",
            "os": "Debian 12",
            "cpu_cores": 2,
            "ram_mb": 4096,
            "disk_gb": 20,
            "network_profile": "isolated",
            "access_method": "web_terminal",
            "timeout_minutes": 90,
            "snapshot_policy": "reset_on_stop"
        },
        "web": {
            "type": "web",
            "target_name": "Vulnerable Bank",
            "vulnerabilities": ["SQLi", "CSRF"],
            "scope": ["http://bank.local"],
            "internal_port": 80
        },
        "network": {
            "type": "network",
            "topology_type": "lan_dmz",
            "hosts": [{"hostname": "gateway", "ip": "10.0.0.1", "os": "Linux", "role": "router", "services": ["ssh"]}],
            "services": [{"port": 22, "protocol": "tcp", "service_name": "ssh"}],
            "traffic_files": ["attack.pcap"]
        },
        "ctf": {
            "type": "ctf",
            "format": "jeopardy",
            "challenge_categories": ["crypto", "web"],
            "dynamic_scoring": False
        }
    }

    return {
        "schema_version": "1.0",
        "lab": {
            "title": title,
            "slug": slug,
            "description": f"Test description for {lab_type} lab.",
            "category": "general",
            "lab_type": lab_type,
            "difficulty": "easy",
            "estimated_minutes": 45
        },
        "environment": env_configs[lab_type],
        "resources": {
            "cpu": 1.0,
            "memory_mb": 1024,
            "storage_mb": 2048,
            "timeout_minutes": 60,
            "max_attempts": 10,
            "network_access": "isolated"
        },
        "tasks": [
            {
                "id": "task-1",
                "title": f"Initial task for {lab_type}",
                "description": "Complete the initial step",
                "instructions": "Follow guidelines",
                "points": 100,
                "difficulty": "easy",
                "order": 1,
                "hints": [{"id": "hint-1", "text": "First hint", "cost_points": 10, "penalty_percent": 10}],
                "flags": [
                    {
                        "id": "flag-1",
                        "flag_value": "FLAG{secret_test_flag_123}",
                        "is_case_sensitive": True,
                        "normalize_whitespace": True,
                        "points": 100,
                        "max_attempts": 10
                    }
                ]
            }
        ],
        "validation": {"mode": "flag", "global_flags": []},
        "access": {"visibility": "public", "requires_enrollment": False},
        "grading": {"mode": "automatic", "passing_score": 70}
    }


@pytest.mark.asyncio
async def test_create_all_six_lab_types(client: TestClient, db_session: AsyncSession):
    """Verifies declarative configuration and creation for all 6 lab types."""
    admin = await create_user(db_session, "admin_labs@pca.uz", UserRole.ADMIN, "Admin Lab")
    token = get_token(client, "admin_labs@pca.uz")

    lab_types = ["file_based", "docker", "vm", "web", "network", "ctf"]
    for ltype in lab_types:
        config = make_sample_config(ltype, f"sample-{ltype}-lab", f"Sample {ltype.upper()} Lab")
        res = client.post(
            "/api/v1/labs",
            headers={"Authorization": f"Bearer {token}"},
            json={"config": config}
        )
        assert res.status_code == 201, f"Failed for {ltype}: {res.text}"
        data = res.json()
        assert data["slug"] == f"sample-{ltype}-lab"
        assert data["lab_type"] == ltype
        assert data["status"] == "draft"
        assert data["version"] == 1
        assert data["points"] == 100


@pytest.mark.asyncio
async def test_invalid_configurations_rejected(client: TestClient, db_session: AsyncSession):
    """Verifies that invalid, mismatched, or out-of-bounds configurations are strictly rejected."""
    admin = await create_user(db_session, "admin_invalid@pca.uz", UserRole.ADMIN, "Admin Invalid")
    token = get_token(client, "admin_invalid@pca.uz")

    # 1. Mismatched environment type and lab_type
    cfg1 = make_sample_config("docker", "bad-env-type", "Bad Env")
    cfg1["environment"]["type"] = "vm"
    r1 = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg1})
    assert r1.status_code == 400
    assert "mos kelmadi" in r1.text

    # 2. Out of bounds CPU (> 16 cores)
    cfg2 = make_sample_config("docker", "bad-cpu", "Bad CPU")
    cfg2["resources"]["cpu"] = 64.0
    r2 = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg2})
    assert r2.status_code == 400

    # 3. Duplicate task IDs
    cfg3 = make_sample_config("docker", "bad-tasks", "Bad Tasks")
    cfg3["tasks"].append(cfg3["tasks"][0])  # Duplicate task-1
    r3 = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg3})
    assert r3.status_code == 400
    assert "unique" in r3.text.lower() or "takrorlanmas" in r3.text.lower()

    # 4. Duplicate flag IDs
    cfg4 = make_sample_config("docker", "bad-flags", "Bad Flags")
    cfg4["validation"]["global_flags"] = [
        {"id": "flag-1", "flag_value": "FLAG{dup}", "points": 50, "max_attempts": 5}
    ]
    r4 = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg4})
    assert r4.status_code == 400

    # 5. Invalid slug format
    cfg5 = make_sample_config("docker", "INVALID_SLUG!!", "Bad Slug")
    r5 = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg5})
    assert r5.status_code == 400


@pytest.mark.asyncio
async def test_safe_yaml_and_json_parsing_and_import(client: TestClient, db_session: AsyncSession):
    """Tests YAML and JSON parsing, safe evaluation, and two-way equivalence."""
    admin = await create_user(db_session, "admin_yaml@pca.uz", UserRole.ADMIN, "Admin YAML")
    token = get_token(client, "admin_yaml@pca.uz")

    cfg = make_sample_config("docker", "yaml-test-lab", "YAML Test Lab")
    yaml_text = LabService.dump_yaml_clean(cfg)

    # 1. Validation endpoint with raw YAML
    r_val = client.post(
        "/api/v1/labs/validate",
        headers={"Authorization": f"Bearer {token}"},
        json={"raw_content": yaml_text, "format": "yaml"}
    )
    assert r_val.status_code == 200
    assert r_val.json()["is_valid"] is True
    assert r_val.json()["canonical_config"]["lab"]["slug"] == "yaml-test-lab"

    # 2. Import endpoint
    r_imp = client.post(
        "/api/v1/labs/import",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": yaml_text, "format": "yaml"}
    )
    assert r_imp.status_code == 200
    assert r_imp.json()["is_valid"] is True

    # 3. Malicious / deep nesting YAML rejection
    nested_yaml = "a:\n" + "\n".join("  " * i + "b:" for i in range(1, 20)) + " c"
    r_bad = client.post(
        "/api/v1/labs/import",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": nested_yaml, "format": "yaml"}
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["is_valid"] is False
    assert any("nesting" in e.lower() or "chuqurligi" in e.lower() for e in r_bad.json()["errors"])


@pytest.mark.asyncio
async def test_lifecycle_validation_and_publishing(client: TestClient, db_session: AsyncSession):
    """Tests state transitions: draft -> publish validation -> unpublish -> archive."""
    admin = await create_user(db_session, "admin_life@pca.uz", UserRole.ADMIN, "Admin Life")
    token = get_token(client, "admin_life@pca.uz")

    # 1. Create lab with empty tasks
    cfg = make_sample_config("web", "life-cycle-lab", "Lifecycle Lab")
    cfg["tasks"] = []
    r_create = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg})
    assert r_create.status_code == 201
    lab_id = r_create.json()["id"]

    # 2. Attempt to publish with no tasks -> rejected 400
    r_pub1 = client.post(f"/api/v1/labs/{lab_id}/publish", headers={"Authorization": f"Bearer {token}"})
    assert r_pub1.status_code == 400
    assert "kamida bitta vazifa" in r_pub1.text

    # 3. Add a valid task
    cfg["tasks"] = [
        {"id": "t-1", "title": "Inspect HTTP headers", "description": "Desc", "points": 50, "difficulty": "easy", "order": 1}
    ]
    r_update = client.put(f"/api/v1/labs/{lab_id}", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg})
    assert r_update.status_code == 200
    assert r_update.json()["version"] == 2

    # 4. Publish successfully
    r_pub2 = client.post(f"/api/v1/labs/{lab_id}/publish", headers={"Authorization": f"Bearer {token}"})
    assert r_pub2.status_code == 200
    assert r_pub2.json()["status"] == "published"
    assert r_pub2.json()["is_published"] is True

    # 5. Unpublish
    r_unpub = client.post(f"/api/v1/labs/{lab_id}/unpublish", headers={"Authorization": f"Bearer {token}"})
    assert r_unpub.status_code == 200
    assert r_unpub.json()["status"] == "unpublished"
    assert r_unpub.json()["is_published"] is False

    # 6. Archive
    r_arch = client.post(f"/api/v1/labs/{lab_id}/archive", headers={"Authorization": f"Bearer {token}"})
    assert r_arch.status_code == 200
    assert r_arch.json()["status"] == "archived"
    assert r_arch.json()["is_archived"] is True


@pytest.mark.asyncio
async def test_rbac_ownership_and_draft_protection(client: TestClient, db_session: AsyncSession):
    """Verifies that Students cannot access Builder endpoints or view drafts, and Instructors cannot edit other labs."""
    inst1 = await create_user(db_session, "inst1@pca.uz", UserRole.INSTRUCTOR, "Instructor One")
    inst2 = await create_user(db_session, "inst2@pca.uz", UserRole.INSTRUCTOR, "Instructor Two")
    student = await create_user(db_session, "student_lab@pca.uz", UserRole.STUDENT, "Student User")

    t_inst1 = get_token(client, "inst1@pca.uz")
    t_inst2 = get_token(client, "inst2@pca.uz")
    t_student = get_token(client, "student_lab@pca.uz")

    # 1. Student cannot create lab -> 403
    cfg = make_sample_config("docker", "student-forbidden-lab", "Forbidden")
    r_s_create = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {t_student}"}, json={"config": cfg})
    assert r_s_create.status_code == 403

    # 2. Instructor 1 creates a lab in draft
    r_i_create = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {t_inst1}"}, json={"config": cfg})
    assert r_i_create.status_code == 201
    lab_id = r_i_create.json()["id"]

    # 3. Student querying draft lab gets 404
    r_s_get = client.get(f"/api/v1/labs/detail/{lab_id}", headers={"Authorization": f"Bearer {t_student}"})
    assert r_s_get.status_code == 404

    # 4. Instructor 2 cannot edit Instructor 1's lab -> 403
    r_i2_edit = client.put(f"/api/v1/labs/{lab_id}", headers={"Authorization": f"Bearer {t_inst2}"}, json={"config": cfg})
    assert r_i2_edit.status_code == 403
    assert "faqat o'zingiz" in r_i2_edit.text

    # 5. Instructor 1 can edit and view their own lab
    r_i1_edit = client.put(f"/api/v1/labs/{lab_id}", headers={"Authorization": f"Bearer {t_inst1}"}, json={"config": cfg})
    assert r_i1_edit.status_code == 200


@pytest.mark.asyncio
async def test_flag_secrecy_and_protection(client: TestClient, db_session: AsyncSession):
    """Verifies that plaintext flags are never revealed to students or unauthorized users."""
    inst = await create_user(db_session, "inst_secret@pca.uz", UserRole.INSTRUCTOR, "Instructor Secret")
    student = await create_user(db_session, "stud_secret@pca.uz", UserRole.STUDENT, "Student Secret")

    t_inst = get_token(client, "inst_secret@pca.uz")
    t_stud = get_token(client, "stud_secret@pca.uz")

    # 1. Create and publish lab with secret flag
    cfg = make_sample_config("file_based", "flag-secret-lab", "Secret Lab")
    cfg["tasks"][0]["flags"][0]["flag_value"] = "FLAG{super_secret_never_leak}"
    r_create = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {t_inst}"}, json={"config": cfg})
    assert r_create.status_code == 201
    lab_id = r_create.json()["id"]

    r_pub = client.post(f"/api/v1/labs/{lab_id}/publish", headers={"Authorization": f"Bearer {t_inst}"})
    assert r_pub.status_code == 200

    # 2. Student fetches published lab -> flag_value MUST be None
    r_stud = client.get(f"/api/v1/labs/detail/{lab_id}", headers={"Authorization": f"Bearer {t_stud}"})
    assert r_stud.status_code == 200
    stud_flags = r_stud.json()["config"]["tasks"][0]["flags"]
    assert stud_flags[0]["flag_value"] is None
    assert stud_flags[0]["flag_hash"] is not None  # Hash is present for validation

    # 3. Owner instructor fetches lab -> flag_value is visible for authoring
    r_owner = client.get(f"/api/v1/labs/detail/{lab_id}", headers={"Authorization": f"Bearer {t_inst}"})
    assert r_owner.status_code == 200
    owner_flags = r_owner.json()["config"]["tasks"][0]["flags"]
    assert owner_flags[0]["flag_value"] == "FLAG{super_secret_never_leak}"

    # 4. Check audit logs don't contain raw flag
    r_logs = client.get(f"/api/v1/labs/{lab_id}/audit-logs", headers={"Authorization": f"Bearer {t_inst}"})
    assert r_logs.status_code == 200
    log_text = str(r_logs.json())
    assert "super_secret_never_leak" not in log_text


@pytest.mark.asyncio
async def test_templates_creation_and_instantiation(client: TestClient, db_session: AsyncSession):
    """Verifies template seeding, custom template creation, and lab instantiation."""
    admin = await create_user(db_session, "admin_tmpl@pca.uz", UserRole.ADMIN, "Admin Tmpl")
    token = get_token(client, "admin_tmpl@pca.uz")

    # 1. List templates -> system templates should be seeded (at least 6)
    r_list = client.get("/api/v1/labs/templates/all", headers={"Authorization": f"Bearer {token}"})
    assert r_list.status_code == 200
    templates = r_list.json()
    assert len(templates) >= 6

    # Find the docker template
    docker_tmpl = next((t for t in templates if t["lab_type"] == "docker"), None)
    assert docker_tmpl is not None

    # 2. Instantiate new lab from this template
    r_instantiate = client.post(
        f"/api/v1/labs/templates/{docker_tmpl['id']}/instantiate",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "Instantiated Docker Lab", "slug": "instantiated-docker-lab"}
    )
    assert r_instantiate.status_code == 201
    new_lab = r_instantiate.json()
    assert new_lab["slug"] == "instantiated-docker-lab"
    assert new_lab["title"] == "Instantiated Docker Lab"
    assert new_lab["status"] == "draft"

    # 3. Verify original template was NOT modified
    r_tmpl_again = client.get(f"/api/v1/labs/templates/{docker_tmpl['id']}", headers={"Authorization": f"Bearer {token}"})
    assert r_tmpl_again.status_code == 200
    assert r_tmpl_again.json()["slug"] == docker_tmpl["slug"]


@pytest.mark.asyncio
async def test_version_history_and_export(client: TestClient, db_session: AsyncSession):
    """Verifies that version snapshots are created on updates and export generates YAML."""
    admin = await create_user(db_session, "admin_ver@pca.uz", UserRole.ADMIN, "Admin Ver")
    token = get_token(client, "admin_ver@pca.uz")

    cfg = make_sample_config("ctf", "ctf-version-lab", "CTF Version Lab")
    r_create = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg})
    assert r_create.status_code == 201
    lab_id = r_create.json()["id"]

    # Update 1
    cfg["lab"]["title"] = "CTF Version Lab Updated"
    r_up1 = client.put(
        f"/api/v1/labs/{lab_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"config": cfg, "changelog": "Qo'shimcha tavsiflar qo'shildi"}
    )
    assert r_up1.status_code == 200
    assert r_up1.json()["version"] == 2

    # Query versions
    r_versions = client.get(f"/api/v1/labs/{lab_id}/versions", headers={"Authorization": f"Bearer {token}"})
    assert r_versions.status_code == 200
    assert len(r_versions.json()) == 2

    # Export lab in YAML
    r_export = client.get(f"/api/v1/labs/{lab_id}/export?format=yaml", headers={"Authorization": f"Bearer {token}"})
    assert r_export.status_code == 200
    assert r_export.json()["format"] == "yaml"
    assert "schema_version: '1.0'" in r_export.json()["content"] or "schema_version: \"1.0\"" in r_export.json()["content"]



@pytest.mark.asyncio
async def test_duplicate_yaml_keys_rejected(client: TestClient, db_session: AsyncSession):
    """Verifies that YAML with duplicate dictionary keys is strictly rejected."""
    admin = await create_user(db_session, "admin_dup_yaml@pca.uz", UserRole.ADMIN, "Admin Dup YAML")
    token = get_token(client, "admin_dup_yaml@pca.uz")

    dup_yaml = """
schema_version: "1.0"
lab:
  title: "First Title"
  title: "Second Title"
  slug: "duplicate-slug-lab"
  description: "Duplicate key test"
  category: "general"
  lab_type: "file_based"
  difficulty: "easy"
  estimated_minutes: 30
environment:
  type: "file_based"
  files: []
resources:
  cpu: 1.0
  memory_mb: 512
  storage_mb: 1024
  timeout_minutes: 60
  max_attempts: 10
  network_access: "none"
tasks: []
validation:
  mode: "flag"
  global_flags: []
access:
  visibility: "public"
  requires_enrollment: false
grading:
  mode: "automatic"
  passing_score: 70
"""
    res = client.post(
        "/api/v1/labs/validate",
        headers={"Authorization": f"Bearer {token}"},
        json={"raw_content": dup_yaml, "format": "yaml"}
    )
    assert res.status_code == 200
    assert res.json()["is_valid"] is False
    assert any("dublikat kalit" in e.lower() or "duplicate" in e.lower() for e in res.json()["errors"])


@pytest.mark.asyncio
async def test_yaml_alias_billion_laughs_limit(client: TestClient, db_session: AsyncSession):
    """Verifies protection against YAML entity expansion (Billion Laughs attack) via alias limits."""
    admin = await create_user(db_session, "admin_alias@pca.uz", UserRole.ADMIN, "Admin Alias")
    token = get_token(client, "admin_alias@pca.uz")

    billion_laughs_yaml = """
a: &a ["item", "item"]
b: &b [*a, *a]
c: &c [*b, *b]
d: &d [*c, *c]
e: &e [*d, *d]
f: &f [*e, *e]
g: [*f, *f]
"""
    res = client.post(
        "/api/v1/labs/import",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": billion_laughs_yaml, "format": "yaml"}
    )
    assert res.status_code == 200
    assert res.json()["is_valid"] is False
    assert any("alias" in e.lower() or "anchor" in e.lower() or "billion" in e.lower() for e in res.json()["errors"])


@pytest.mark.asyncio
async def test_strict_docker_image_validation(client: TestClient, db_session: AsyncSession):
    """Verifies that Docker image references follow strict OCI/Docker specification and reject malicious inputs."""
    from backend.app.schemas.lab_config import DockerEnvironmentConfig

    # 1. Valid image names
    valid_images = [
        "ubuntu:22.04",
        "cyberacademy/soc-lab:1.0",
        "docker.io/library/alpine:latest",
        "registry.cyber.uz:5000/pentest/web-target:v2.1",
    ]
    for img in valid_images:
        cfg = DockerEnvironmentConfig(image=img)
        assert cfg.image == img

    # 2. Malicious or dangerous image names
    invalid_images = [
        "cyberacademy/lab; rm -rf /",
        "cyberacademy/lab && cat /etc/passwd",
        "cyberacademy/lab | sh",
        "cyberacademy/lab --privileged",
        "cyberacademy/lab -v /var/run/docker.sock:/var/run/docker.sock",
        "cyberacademy/lab:tag/../../../etc/shadow",
        "file:///etc/shadow",
    ]
    for img in invalid_images:
        with pytest.raises(Exception):
            DockerEnvironmentConfig(image=img)


@pytest.mark.asyncio
async def test_hmac_flag_verification_and_secrecy(client: TestClient, db_session: AsyncSession):
    """Verifies that flag hashes are generated using HMAC-SHA256 and constant-time verification succeeds."""
    from backend.app.schemas.lab_config import FlagConfig, verify_flag_submission, compute_flag_hmac

    # 1. Keyed HMAC computation
    flag = FlagConfig(
        id="f-hmac-1",
        flag_value="FLAG{hmac_secret_token_777}",
        is_case_sensitive=True,
        normalize_whitespace=True,
    )
    assert flag.flag_hash is not None
    assert flag.flag_hash == compute_flag_hmac("FLAG{hmac_secret_token_777}")

    # 2. Verification with correct flag (exact and with surrounding whitespace)
    assert verify_flag_submission("  FLAG{hmac_secret_token_777}  ", flag) is True
    # Verification with wrong flag
    assert verify_flag_submission("FLAG{wrong_token}", flag) is False

    # 3. Case insensitive flag verification
    flag_ci = FlagConfig(
        id="f-hmac-2",
        flag_value="FLAG{CASE_INSENSITIVE}",
        is_case_sensitive=False,
        normalize_whitespace=True,
    )
    assert verify_flag_submission("flag{case_insensitive}", flag_ci) is True
    assert verify_flag_submission("FLAG{case_insensitive}", flag_ci) is True


@pytest.mark.asyncio
async def test_flag_secrecy_in_version_history_and_export(client: TestClient, db_session: AsyncSession):
    """Verifies that unauthorized instructors cannot export or view version snapshots of other instructors' labs."""
    inst1 = await create_user(db_session, "inst_exp1@pca.uz", UserRole.INSTRUCTOR, "Instructor Exp 1")
    inst2 = await create_user(db_session, "inst_exp2@pca.uz", UserRole.INSTRUCTOR, "Instructor Exp 2")

    t1 = get_token(client, "inst_exp1@pca.uz")
    t2 = get_token(client, "inst_exp2@pca.uz")

    cfg = make_sample_config("file_based", "export-protect-lab", "Export Protect Lab")
    cfg["tasks"][0]["flags"][0]["flag_value"] = "FLAG{classified_instructor_secret}"

    # Instructor 1 creates the lab
    r_create = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {t1}"}, json={"config": cfg})
    assert r_create.status_code == 201
    lab_id = r_create.json()["id"]

    # Instructor 2 attempts to export Instructor 1's lab -> 403 Forbidden
    r_exp2 = client.get(f"/api/v1/labs/{lab_id}/export?format=yaml", headers={"Authorization": f"Bearer {t2}"})
    assert r_exp2.status_code == 403

    # Instructor 2 attempts to view version snapshot -> 403 Forbidden
    r_ver2 = client.get(f"/api/v1/labs/{lab_id}/versions/1", headers={"Authorization": f"Bearer {t2}"})
    assert r_ver2.status_code == 403

    # Instructor 1 (owner) can export safely
    r_exp1 = client.get(f"/api/v1/labs/{lab_id}/export?format=yaml", headers={"Authorization": f"Bearer {t1}"})
    assert r_exp1.status_code == 200


@pytest.mark.asyncio
async def test_safe_deletion_with_active_sessions_blocked(client: TestClient, db_session: AsyncSession):
    """Verifies that labs with existing sessions cannot be deleted, preserving audit and activity data."""
    from backend.app.models.lab import LabSession, LabSessionStatus
    from datetime import datetime, timezone

    admin = await create_user(db_session, "admin_del@pca.uz", UserRole.ADMIN, "Admin Del")
    token = get_token(client, "admin_del@pca.uz")

    cfg = make_sample_config("docker", "safe-delete-lab", "Safe Delete Lab")
    r_create = client.post("/api/v1/labs", headers={"Authorization": f"Bearer {token}"}, json={"config": cfg})
    assert r_create.status_code == 201
    lab_id = uuid.UUID(r_create.json()["id"])

    # Create a session for this lab
    session = LabSession(
        user_id=admin.id,
        lab_id=lab_id,
        status=LabSessionStatus.RUNNING.value,
        expires_at=datetime.now(timezone.utc)
    )
    db_session.add(session)
    await db_session.commit()

    # Attempt deletion -> blocked 400
    r_del = client.delete(f"/api/v1/labs/{lab_id}", headers={"Authorization": f"Bearer {token}"})
    assert r_del.status_code == 400
    assert "sessiyalari mavjud" in r_del.text
