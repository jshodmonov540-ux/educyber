import pytest
import io
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from backend.app.core.security import hash_password
from backend.app.models.user import User, UserRole
from backend.app.models.course import Course, Module, Lesson, CourseAccessType, LessonType
from backend.app.models.offline_group import OfflineGroup, OfflineStudent


async def create_user(db: AsyncSession, email: str, role: UserRole, full_name: str) -> User:
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password("EduPassword123!"),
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
        "password": "EduPassword123!"
    })
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_course_crud_and_rbac(client: TestClient, db_session: AsyncSession):
    """Verifies course creation, updates, and instructor ownership boundaries."""
    admin = await create_user(db_session, "admin_edu@pca.uz", UserRole.ADMIN, "Admin Edu")
    inst1 = await create_user(db_session, "inst1_edu@pca.uz", UserRole.INSTRUCTOR, "Instructor 1")
    inst2 = await create_user(db_session, "inst2_edu@pca.uz", UserRole.INSTRUCTOR, "Instructor 2")
    student = await create_user(db_session, "student_edu@pca.uz", UserRole.STUDENT, "Student Edu")

    token_inst1 = get_token(client, "inst1_edu@pca.uz")
    token_inst2 = get_token(client, "inst2_edu@pca.uz")
    token_admin = get_token(client, "admin_edu@pca.uz")
    token_student = get_token(client, "student_edu@pca.uz")

    # 1. Student CANNOT create course -> 403
    r_stud = client.post(
        "/api/v1/courses",
        json={"title": "Hacker Course", "slug": "hacker-course", "description": "Desc"},
        headers={"Authorization": f"Bearer {token_student}"}
    )
    assert r_stud.status_code == 403

    # 2. Instructor 1 creates course -> 201
    r_create = client.post(
        "/api/v1/courses",
        json={
            "title": "Network Penetration Testing",
            "slug": "network-pentest",
            "description": "Amaliy tarmoq xavfsizligi",
            "category": "Pentest",
            "difficulty": "intermediate",
            "price": 300000,
            "is_published": False,
        },
        headers={"Authorization": f"Bearer {token_inst1}"}
    )
    assert r_create.status_code == 201
    c_data = r_create.json()
    course_id = c_data["id"]

    # 3. Instructor 2 CANNOT edit Instructor 1's course -> 403 Forbidden
    r_bad_edit = client.put(
        f"/api/v1/courses/{course_id}",
        json={"title": "Hacked Title"},
        headers={"Authorization": f"Bearer {token_inst2}"}
    )
    assert r_bad_edit.status_code == 403

    # 4. Admin CAN edit Instructor 1's course -> 200
    r_admin_edit = client.put(
        f"/api/v1/courses/{course_id}",
        json={"title": "Network Pentest Pro", "is_published": True},
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    assert r_admin_edit.status_code == 200
    assert r_admin_edit.json()["title"] == "Network Pentest Pro"
    assert r_admin_edit.json()["is_published"] is True


@pytest.mark.asyncio
async def test_module_and_lesson_authoring_and_reorder(client: TestClient, db_session: AsyncSession):
    """Verifies adding modules, diverse lesson types, and reordering."""
    inst = await create_user(db_session, "inst_author@pca.uz", UserRole.INSTRUCTOR, "Author Instructor")
    token = get_token(client, "inst_author@pca.uz")
    headers = {"Authorization": f"Bearer {token}"}

    # Create Course
    r_c = client.post(
        "/api/v1/courses",
        json={"title": "SOC Analyst Career", "slug": "soc-career", "description": "Full track"},
        headers=headers
    )
    course_id = r_c.json()["id"]

    # Create Module 1 & Module 2
    r_m1 = client.post(f"/api/v1/courses/{course_id}/modules", json={"title": "Modul 1: Asoslar"}, headers=headers)
    assert r_m1.status_code == 201
    m1_id = r_m1.json()["id"]

    r_m2 = client.post(f"/api/v1/courses/{course_id}/modules", json={"title": "Modul 2: Amaliyot"}, headers=headers)
    assert r_m2.status_code == 201
    m2_id = r_m2.json()["id"]

    # Create diverse lesson types in Module 1: Video, Text, PDF, Code, Quiz
    l1 = client.post(
        f"/api/v1/courses/modules/{m1_id}/lessons",
        json={"title": "Video Dars", "slug": "video-dars", "lesson_type": "video", "duration_minutes": 15, "is_preview": True},
        headers=headers
    )
    assert l1.status_code == 201
    l1_id = l1.json()["id"]

    l2 = client.post(
        f"/api/v1/courses/modules/{m1_id}/lessons",
        json={"title": "Qo'llanma PDF", "slug": "pdf-dars", "lesson_type": "pdf", "file_attachment_url": "/uploads/materials/guide.pdf"},
        headers=headers
    )
    assert l2.status_code == 201
    l2_id = l2.json()["id"]

    l3 = client.post(
        f"/api/v1/courses/modules/{m1_id}/lessons",
        json={"title": "Python Skript", "slug": "code-dars", "lesson_type": "code", "content_markdown": "```python\nprint('Hello')\n```"},
        headers=headers
    )
    assert l3.status_code == 201
    l3_id = l3.json()["id"]

    # Reorder lessons inside module
    r_reorder = client.post(
        f"/api/v1/courses/modules/{m1_id}/lessons/reorder",
        json={"items": [{"id": l3_id, "order_index": 1}, {"id": l1_id, "order_index": 2}, {"id": l2_id, "order_index": 3}]},
        headers=headers
    )
    assert r_reorder.status_code == 200


@pytest.mark.asyncio
async def test_catalog_visibility_and_draft_protection(client: TestClient, db_session: AsyncSession):
    """Ensures draft courses are hidden from students and public catalog."""
    admin = await create_user(db_session, "admin_draft@pca.uz", UserRole.ADMIN, "Admin Draft")
    student = await create_user(db_session, "stud_draft@pca.uz", UserRole.STUDENT, "Student Draft")

    token_admin = get_token(client, "admin_draft@pca.uz")
    token_stud = get_token(client, "stud_draft@pca.uz")

    # Admin creates unpublished draft course
    r_draft = client.post(
        "/api/v1/courses",
        json={"title": "Secret Draft Course", "slug": "secret-draft", "description": "Unpublished", "is_published": False},
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    draft_id = r_draft.json()["id"]

    # 1. Draft course does NOT appear in public catalog
    r_cat = client.get("/api/v1/courses")
    assert r_cat.status_code == 200
    slugs = [item["slug"] for item in r_cat.json()["items"]]
    assert "secret-draft" not in slugs

    # 2. Student accessing draft course directly receives 404 Not Found
    r_stud_view = client.get(f"/api/v1/courses/{draft_id}", headers={"Authorization": f"Bearer {token_stud}"})
    assert r_stud_view.status_code == 404

    # 3. Admin CAN view draft course -> 200
    r_admin_view = client.get(f"/api/v1/courses/{draft_id}", headers={"Authorization": f"Bearer {token_admin}"})
    assert r_admin_view.status_code == 200
    assert r_admin_view.json()["is_published"] is False


@pytest.mark.asyncio
async def test_free_preview_lessons_access_control(client: TestClient, db_session: AsyncSession):
    """
    Verifies that for paid courses, the first 2 lessons are accessible as preview,
    while lesson 3 is strictly blocked with 403 Forbidden on the backend.
    """
    admin = await create_user(db_session, "admin_preview@pca.uz", UserRole.ADMIN, "Admin Preview")
    student = await create_user(db_session, "stud_preview@pca.uz", UserRole.STUDENT, "Student Preview")

    token_admin = get_token(client, "admin_preview@pca.uz")
    token_stud = get_token(client, "stud_preview@pca.uz")

    # Create Paid Course with free_preview_lessons_count = 2
    r_course = client.post(
        "/api/v1/courses",
        json={
            "title": "Paid Cybersecurity Defense",
            "slug": "paid-defense",
            "description": "Paid course with 2 free preview lessons",
            "access_type": "paid",
            "price": 500000,
            "free_preview_lessons_count": 2,
            "is_published": True,
        },
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    course_id = r_course.json()["id"]

    # Add module
    r_mod = client.post(
        f"/api/v1/courses/{course_id}/modules",
        json={"title": "Modul 1"},
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    mod_id = r_mod.json()["id"]

    # Add Lesson 1 (Preview idx 0), Lesson 2 (Preview idx 1), Lesson 3 (Protected idx 2)
    l1 = client.post(f"/api/v1/courses/modules/{mod_id}/lessons", json={"title": "Preview 1", "slug": "p1", "content_markdown": "Open content 1"}, headers={"Authorization": f"Bearer {token_admin}"}).json()
    l2 = client.post(f"/api/v1/courses/modules/{mod_id}/lessons", json={"title": "Preview 2", "slug": "p2", "content_markdown": "Open content 2"}, headers={"Authorization": f"Bearer {token_admin}"}).json()
    l3 = client.post(f"/api/v1/courses/modules/{mod_id}/lessons", json={"title": "Protected 3", "slug": "p3", "content_markdown": "SECRET CONTENT 3"}, headers={"Authorization": f"Bearer {token_admin}"}).json()

    # 1. Student can open Lesson 1 -> 200
    r_l1 = client.get(f"/api/v1/courses/{course_id}/lessons/{l1['id']}", headers={"Authorization": f"Bearer {token_stud}"})
    assert r_l1.status_code == 200
    assert r_l1.json()["content_markdown"] == "Open content 1"

    # 2. Student can open Lesson 2 -> 200
    r_l2 = client.get(f"/api/v1/courses/{course_id}/lessons/{l2['id']}", headers={"Authorization": f"Bearer {token_stud}"})
    assert r_l2.status_code == 200
    assert r_l2.json()["content_markdown"] == "Open content 2"

    # 3. Student CANNOT open Lesson 3 -> 403 Forbidden!
    r_l3 = client.get(f"/api/v1/courses/{course_id}/lessons/{l3['id']}", headers={"Authorization": f"Bearer {token_stud}"})
    assert r_l3.status_code == 403
    assert "ruxsat yetarli emas" in r_l3.json()["error"]["message"]


@pytest.mark.asyncio
async def test_offline_group_entitlement(client: TestClient, db_session: AsyncSession):
    """
    Verifies that a student in an offline group gets full course access
    without needing online payment.
    """
    admin = await create_user(db_session, "admin_offline@pca.uz", UserRole.ADMIN, "Admin Offline")
    student = await create_user(db_session, "stud_offline@pca.uz", UserRole.STUDENT, "Student Offline")

    token_admin = get_token(client, "admin_offline@pca.uz")
    token_stud = get_token(client, "stud_offline@pca.uz")

    # 1. Create Paid Course with 0 preview lessons
    r_course = client.post(
        "/api/v1/courses",
        json={
            "title": "Offline Exclusive Course",
            "slug": "offline-exclusive",
            "description": "Paid course",
            "access_type": "paid",
            "price": 1000000,
            "free_preview_lessons_count": 0,
            "is_published": True,
        },
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    course_id = r_course.json()["id"]

    r_mod = client.post(f"/api/v1/courses/{course_id}/modules", json={"title": "M1"}, headers={"Authorization": f"Bearer {token_admin}"})
    mod_id = r_mod.json()["id"]
    les = client.post(f"/api/v1/courses/modules/{mod_id}/lessons", json={"title": "Exclusive Lesson", "slug": "ex1", "content_markdown": "Top Secret Lab Manual"}, headers={"Authorization": f"Bearer {token_admin}"}).json()

    # Before joining group: Student blocked -> 403
    r_before = client.get(f"/api/v1/courses/{course_id}/lessons/{les['id']}", headers={"Authorization": f"Bearer {token_stud}"})
    assert r_before.status_code == 403

    # 2. Admin creates offline group for this course
    r_grp = client.post(
        "/api/v1/courses/offline-groups/create",
        json={"name": "Toshkent Offline SOC-01", "course_id": course_id, "schedule_info": "Dush, Chor, Juma 19:00"},
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    assert r_grp.status_code == 201
    group_id = r_grp.json()["id"]

    # 3. Admin adds student to offline group
    r_add = client.post(
        f"/api/v1/courses/offline-groups/{group_id}/students",
        json={"user_id": str(student.id)},
        headers={"Authorization": f"Bearer {token_admin}"}
    )
    assert r_add.status_code == 200

    # 4. Student now has full access to the protected lesson -> 200!
    r_after = client.get(f"/api/v1/courses/{course_id}/lessons/{les['id']}", headers={"Authorization": f"Bearer {token_stud}"})
    assert r_after.status_code == 200
    assert r_after.json()["content_markdown"] == "Top Secret Lab Manual"


@pytest.mark.asyncio
async def test_file_upload_validation(client: TestClient, db_session: AsyncSession):
    """Verifies file upload security: blocks illegal mime types and accepts valid ones."""
    admin = await create_user(db_session, "admin_upload@pca.uz", UserRole.ADMIN, "Admin Upload")
    token_admin = get_token(client, "admin_upload@pca.uz")
    headers = {"Authorization": f"Bearer {token_admin}"}

    # 1. Illegal file type (executable .exe) -> 400 Bad Request
    fake_exe = io.BytesIO(b"MZ\x90\x00\x03\x00\x00\x00")
    r_bad = client.post(
        "/api/v1/courses/upload?folder=courses",
        files={"file": ("malware.exe", fake_exe, "application/x-msdownload")},
        headers=headers
    )
    assert r_bad.status_code == 400
    assert "Fayl turi ruxsat etilmagan" in r_bad.json()["error"]["message"]

    # 2. Valid PNG image -> 200
    valid_png = io.BytesIO(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01")
    r_ok = client.post(
        "/api/v1/courses/upload?folder=courses",
        files={"file": ("cover.png", valid_png, "image/png")},
        headers=headers
    )
    assert r_ok.status_code == 200
    assert "/uploads/courses/" in r_ok.json()["url"]
