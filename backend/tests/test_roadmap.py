import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole


async def create_user(db: AsyncSession, email: str, role: UserRole, full_name: str) -> User:
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password("RoadmapPass123!"),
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
        "password": "RoadmapPass123!"
    })
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_roadmap_crud_and_rbac(client: TestClient, db_session: AsyncSession):
    """Verifies roadmap creation, ownership restrictions, and admin overrides."""
    admin = await create_user(db_session, "admin_rm@pca.uz", UserRole.ADMIN, "Admin RM")
    inst1 = await create_user(db_session, "inst1_rm@pca.uz", UserRole.INSTRUCTOR, "Instructor 1")
    inst2 = await create_user(db_session, "inst2_rm@pca.uz", UserRole.INSTRUCTOR, "Instructor 2")
    student = await create_user(db_session, "stud_rm@pca.uz", UserRole.STUDENT, "Student RM")

    token_admin = get_token(client, "admin_rm@pca.uz")
    token_inst1 = get_token(client, "inst1_rm@pca.uz")
    token_inst2 = get_token(client, "inst2_rm@pca.uz")
    token_stud = get_token(client, "stud_rm@pca.uz")

    # 1. Student CANNOT create roadmap -> 403
    r_stud = client.post(
        "/api/v1/roadmaps",
        json={"title": "Hacker Path", "slug": "hacker-path", "description": "Desc"},
        headers={"Authorization": f"Bearer {token_stud}"}
    )
    assert r_stud.status_code == 403

    # 2. Instructor 1 creates roadmap -> 201
    r_inst1 = client.post(
        "/api/v1/roadmaps",
        json={
            "title": "SOC Analyst Career Path",
            "slug": "soc-analyst-career",
            "description": "Noldan professional SOC mutaxassisigacha yo'l xaritasi",
            "category": "SOC Analyst",
            "difficulty": "beginner",
            "estimated_hours": 60,
            "learning_objectives": ["SIEM tizimlari", "Log tahlili"],
            "skills_to_acquire": ["Splunk", "Wireshark", "Suricata"],
            "is_published": False,
        },
        headers={"Authorization": f"Bearer {token_inst1}"}
    )
    assert r_inst1.status_code == 201
    rm_id = r_inst1.json()["id"]

    # 3. Instructor 2 CANNOT edit Instructor 1's roadmap -> 403
    r_bad_edit = client.put(
        f"/api/v1/roadmaps/{rm_id}",
        json={"title": "Hacked Title"},
        headers={"Authorization": f"Bearer {token_inst2}"}
    )
    assert r_bad_edit.status_code == 403

    # 4. Admin CAN edit Instructor 1's roadmap -> 200
    r_admin_edit = client.put(
        f"/api/v1/roadmaps/{rm_id}",
        json={"title": "SOC Analyst Master Path", "is_published": True},
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    assert r_admin_edit.status_code == 200
    assert r_admin_edit.json()["title"] == "SOC Analyst Master Path"
    assert r_admin_edit.json()["is_published"] is True


@pytest.mark.asyncio
async def test_roadmap_catalog_and_draft_protection(client: TestClient, db_session: AsyncSession):
    """Ensures unpublished draft roadmaps are hidden from public and students."""
    admin = await create_user(db_session, "admin_draft_rm@pca.uz", UserRole.ADMIN, "Admin Draft RM")
    student = await create_user(db_session, "stud_draft_rm@pca.uz", UserRole.STUDENT, "Student Draft RM")

    token_admin = get_token(client, "admin_draft_rm@pca.uz")
    token_stud = get_token(client, "stud_draft_rm@pca.uz")

    # Admin creates draft roadmap
    r_create = client.post(
        "/api/v1/roadmaps",
        json={
            "title": "Draft Malware Analyst",
            "slug": "draft-malware",
            "description": "Unpublished malware analysis",
            "category": "Malware Analyst",
            "is_published": False,
        },
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    draft_id = r_create.json()["id"]

    # 1. Draft roadmap does NOT appear in public catalog
    r_cat = client.get("/api/v1/roadmaps")
    assert r_cat.status_code == 200
    slugs = [item["slug"] for item in r_cat.json()["items"]]
    assert "draft-malware" not in slugs

    # 2. Student accessing draft roadmap directly gets 404 Not Found
    r_stud_view = client.get(f"/api/v1/roadmaps/{draft_id}", headers={"Authorization": f"Bearer {token_stud}"})
    assert r_stud_view.status_code == 404

    # 3. Admin CAN view draft roadmap -> 200
    r_admin_view = client.get(f"/api/v1/roadmaps/{draft_id}", headers={"Authorization": f"Bearer {token_admin}"})
    assert r_admin_view.status_code == 200
    assert r_admin_view.json()["is_published"] is False


@pytest.mark.asyncio
async def test_stage_and_topic_authoring_and_reorder(client: TestClient, db_session: AsyncSession):
    """Verifies creating stages, topics, resources, and reordering."""
    admin = await create_user(db_session, "admin_author_rm@pca.uz", UserRole.ADMIN, "Admin Author RM")
    token = get_token(client, "admin_author_rm@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    # Create published roadmap
    r_rm = client.post(
        "/api/v1/roadmaps",
        json={"title": "Pentester Roadmap", "slug": "pentester-rm", "description": "Pentesting", "is_published": True},
        headers=headers
    )
    rm_id = r_rm.json()["id"]

    # Add Stage 1 & Stage 2
    s1 = client.post(f"/api/v1/roadmaps/{rm_id}/stages", json={"title": "Stage 1: Networking", "order_index": 0}, headers=headers).json()
    s2 = client.post(f"/api/v1/roadmaps/{rm_id}/stages", json={"title": "Stage 2: Web Exploitation", "order_index": 1}, headers=headers).json()

    # Reorder stages: s2 -> 0, s1 -> 1
    r_reorder_stages = client.post(
        f"/api/v1/roadmaps/{rm_id}/stages/reorder",
        json={"items": [{"id": s2["id"], "order_index": 0}, {"id": s1["id"], "order_index": 1}]},
        headers=headers
    )
    assert r_reorder_stages.status_code == 200

    # Add Topics to Stage 1
    t1 = client.post(f"/api/v1/roadmaps/stages/{s1['id']}/topics", json={"title": "TCP/IP Basics", "slug": "tcp-ip", "description": "Protocols", "order_index": 0}, headers=headers).json()
    t2 = client.post(f"/api/v1/roadmaps/stages/{s1['id']}/topics", json={"title": "DNS & DHCP", "slug": "dns-dhcp", "description": "Services", "order_index": 1}, headers=headers).json()

    # Add Resource to Topic 1
    r_res = client.post(
        f"/api/v1/roadmaps/topics/{t1['id']}/resources",
        json={"resource_type": "text", "title": "TCP Handshake Guide", "content": "SYN -> SYN-ACK -> ACK"},
        headers=headers
    )
    assert r_res.status_code == 201

    # Verify syllabus includes stage, topic, and resource
    r_view = client.get(f"/api/v1/roadmaps/{rm_id}")
    assert r_view.status_code == 200
    assert r_view.json()["topics_count"] == 2


@pytest.mark.asyncio
async def test_prerequisite_validation_and_circular_prevention(client: TestClient, db_session: AsyncSession):
    """
    Verifies prerequisite linking and strictly tests that circular prerequisite dependencies
    (A -> B -> C -> A) are prevented and rejected with HTTP 400.
    """
    admin = await create_user(db_session, "admin_prereq@pca.uz", UserRole.ADMIN, "Admin Prereq")
    token = get_token(client, "admin_prereq@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    # Create Roadmap & Stage
    rm = client.post("/api/v1/roadmaps", json={"title": "Prereq Test Path", "slug": "prereq-path", "description": "Desc", "is_published": True}, headers=headers).json()
    stage = client.post(f"/api/v1/roadmaps/{rm['id']}/stages", json={"title": "Main Stage"}, headers=headers).json()

    # Create 3 topics: Topic A, Topic B, Topic C
    tA = client.post(f"/api/v1/roadmaps/stages/{stage['id']}/topics", json={"title": "Linux Basics (A)", "slug": "topic-a", "description": "A"}, headers=headers).json()
    tB = client.post(f"/api/v1/roadmaps/stages/{stage['id']}/topics", json={"title": "Linux Admin (B)", "slug": "topic-b", "description": "B"}, headers=headers).json()
    tC = client.post(f"/api/v1/roadmaps/stages/{stage['id']}/topics", json={"title": "Linux Security (C)", "slug": "topic-c", "description": "C"}, headers=headers).json()

    # 1. Topic cannot be its own prerequisite -> 400
    r_self = client.post(
        f"/api/v1/roadmaps/topics/{tA['id']}/prerequisites",
        json={"prerequisite_topic_id": tA["id"]},
        headers=headers
    )
    assert r_self.status_code == 400

    # 2. Add legitimate prerequisites:
    # B requires A (A must be done before B)
    r_b_req_a = client.post(
        f"/api/v1/roadmaps/topics/{tB['id']}/prerequisites",
        json={"prerequisite_topic_id": tA["id"]},
        headers=headers
    )
    assert r_b_req_a.status_code == 201

    # C requires B (B must be done before C)
    r_c_req_b = client.post(
        f"/api/v1/roadmaps/topics/{tC['id']}/prerequisites",
        json={"prerequisite_topic_id": tB["id"]},
        headers=headers
    )
    assert r_c_req_b.status_code == 201

    # 3. CIRCULAR ATTEMPT: Try to make A require C (A -> C, while C -> B -> A)
    # This forms a cycle: A requires C, C requires B, B requires A!
    r_cycle = client.post(
        f"/api/v1/roadmaps/topics/{tA['id']}/prerequisites",
        json={"prerequisite_topic_id": tC["id"]},
        headers=headers
    )
    assert r_cycle.status_code == 400
    assert "circular" in r_cycle.json()["error"]["message"].lower() or "aylana" in r_cycle.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_student_enrollment_prerequisites_and_progress_tracking(client: TestClient, db_session: AsyncSession):
    """
    Verifies student roadmap enrollment, prerequisite locking, sequential topic completion,
    and accurate backend calculation of stage and roadmap progress percentages.
    """
    admin = await create_user(db_session, "admin_prog@pca.uz", UserRole.ADMIN, "Admin Prog")
    stud1 = await create_user(db_session, "stud1_prog@pca.uz", UserRole.STUDENT, "Student One")
    stud2 = await create_user(db_session, "stud2_prog@pca.uz", UserRole.STUDENT, "Student Two")

    token_admin = get_token(client, "admin_prog@pca.uz")
    token_stud1 = get_token(client, "stud1_prog@pca.uz")
    token_stud2 = get_token(client, "stud2_prog@pca.uz")

    # Admin creates roadmap with 1 stage and 2 topics
    rm = client.post(
        "/api/v1/roadmaps",
        json={"title": "DFIR Roadmap", "slug": "dfir-roadmap", "description": "Digital Forensics", "is_published": True},
        headers={"Authorization": f"Bearer {token_admin}"}
    ).json()
    rm_id = rm["id"]

    stage = client.post(
        f"/api/v1/roadmaps/{rm_id}/stages",
        json={"title": "Stage 1: Evidence Gathering"},
        headers={"Authorization": f"Bearer {token_admin}"}
    ).json()
    st_id = stage["id"]

    t1 = client.post(
        f"/api/v1/roadmaps/stages/{st_id}/topics",
        json={"title": "Disk Imaging (Topic 1)", "slug": "disk-imaging", "description": "DD tool"},
        headers={"Authorization": f"Bearer {token_admin}"}
    ).json()

    t2 = client.post(
        f"/api/v1/roadmaps/stages/{st_id}/topics",
        json={"title": "Memory Forensics (Topic 2)", "slug": "memory-forensics", "description": "Volatility"},
        headers={"Authorization": f"Bearer {token_admin}"}
    ).json()

    # Topic 2 requires Topic 1
    client.post(
        f"/api/v1/roadmaps/topics/{t2['id']}/prerequisites",
        json={"prerequisite_topic_id": t1["id"]},
        headers={"Authorization": f"Bearer {token_admin}"}
    )

    # 1. Student 1 enrolls in roadmap -> 200
    r_enroll = client.post(f"/api/v1/roadmaps/{rm_id}/enroll", headers={"Authorization": f"Bearer {token_stud1}"})
    assert r_enroll.status_code == 200
    assert r_enroll.json()["enrolled"] is True

    # 2. Student 1 CANNOT complete Topic 2 directly because Topic 1 prerequisite is missing -> 400
    r_bad_comp = client.post(
        f"/api/v1/roadmaps/{rm_id}/topics/{t2['id']}/complete",
        headers={"Authorization": f"Bearer {token_stud1}"}
    )
    assert r_bad_comp.status_code == 400
    assert "prerequisite" in r_bad_comp.json()["error"]["message"].lower()

    # 3. Student 1 completes Topic 1 -> 200
    r_comp1 = client.post(
        f"/api/v1/roadmaps/{rm_id}/topics/{t1['id']}/complete",
        headers={"Authorization": f"Bearer {token_stud1}"}
    )
    assert r_comp1.status_code == 200
    res1 = r_comp1.json()
    assert res1["is_completed"] is True
    assert res1["stage_progress_percentage"] == 50
    assert res1["roadmap_progress_percentage"] == 50
    assert res1["is_roadmap_completed"] is False

    # 4. Now that Topic 1 is completed, Topic 2 is unlocked and can be completed -> 200
    r_comp2 = client.post(
        f"/api/v1/roadmaps/{rm_id}/topics/{t2['id']}/complete",
        headers={"Authorization": f"Bearer {token_stud1}"}
    )
    assert r_comp2.status_code == 200
    res2 = r_comp2.json()
    assert res2["stage_progress_percentage"] == 100
    assert res2["roadmap_progress_percentage"] == 100
    assert res2["is_roadmap_completed"] is True

    # 5. Student Isolation: Student 2 has NOT completed any topic -> 0% progress
    r_stud2_rm = client.get(f"/api/v1/roadmaps/{rm_id}", headers={"Authorization": f"Bearer {token_stud2}"})
    assert r_stud2_rm.status_code == 200
    assert r_stud2_rm.json()["progress_percentage"] == 0

    # 6. Student 1 enrolled roadmaps list reflects 100% completion
    r_stud1_list = client.get("/api/v1/student/roadmaps", headers={"Authorization": f"Bearer {token_stud1}"})
    assert r_stud1_list.status_code == 200
    assert len(r_stud1_list.json()) >= 1
    assert r_stud1_list.json()[0]["progress_percentage"] == 100


@pytest.mark.asyncio
async def test_duplicate_completion_idempotency(client: TestClient, db_session: AsyncSession):
    """Ensures completing a topic multiple times does not duplicate progress or raise errors."""
    admin = await create_user(db_session, "admin_idem@pca.uz", UserRole.ADMIN, "Admin Idem")
    stud = await create_user(db_session, "stud_idem@pca.uz", UserRole.STUDENT, "Student Idem")

    token_admin = get_token(client, "admin_idem@pca.uz")
    token_stud = get_token(client, "stud_idem@pca.uz")

    rm = client.post(
        "/api/v1/roadmaps",
        json={"title": "Idem RM", "slug": "idem-rm", "description": "Desc", "is_published": True},
        headers={"Authorization": f"Bearer {token_admin}"}
    ).json()
    stage = client.post(
        f"/api/v1/roadmaps/{rm['id']}/stages",
        json={"title": "Stage 1"},
        headers={"Authorization": f"Bearer {token_admin}"}
    ).json()
    topic = client.post(
        f"/api/v1/roadmaps/stages/{stage['id']}/topics",
        json={"title": "Independent Topic", "slug": "ind-topic", "description": "Desc"},
        headers={"Authorization": f"Bearer {token_admin}"}
    ).json()

    # Complete topic first time -> 200
    r1 = client.post(f"/api/v1/roadmaps/{rm['id']}/topics/{topic['id']}/complete", headers={"Authorization": f"Bearer {token_stud}"})
    assert r1.status_code == 200
    assert r1.json()["is_completed"] is True

    # Complete topic second time -> 200 (idempotent, no duplicate crash)
    r2 = client.post(f"/api/v1/roadmaps/{rm['id']}/topics/{topic['id']}/complete", headers={"Authorization": f"Bearer {token_stud}"})
    assert r2.status_code == 200
    assert r2.json()["roadmap_progress_percentage"] == 100
