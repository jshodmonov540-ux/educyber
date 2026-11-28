import uuid
from typing import Optional, Sequence
from sqlalchemy import select, and_, or_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.lab import Lab, LabTemplate, LabVersion, LabAuditLog


class LabRepository:

    @staticmethod
    async def get_by_id(db: AsyncSession, lab_id: uuid.UUID) -> Optional[Lab]:
        result = await db.execute(select(Lab).where(Lab.id == lab_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_slug(db: AsyncSession, slug: str) -> Optional[Lab]:
        result = await db.execute(select(Lab).where(Lab.slug == slug))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_labs(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 50,
        lab_type: Optional[str] = None,
        difficulty: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        is_archived: Optional[bool] = False,
        search: Optional[str] = None,
        created_by: Optional[uuid.UUID] = None,
        is_published: Optional[bool] = None,
    ) -> Sequence[Lab]:
        query = select(Lab)
        conditions = []

        if is_archived is not None:
            conditions.append(Lab.is_archived == is_archived)

        if is_published is not None:
            conditions.append(Lab.is_published == is_published)

        if status:
            conditions.append(Lab.status == status)

        if lab_type:
            conditions.append(Lab.lab_type == lab_type)

        if difficulty:
            conditions.append(Lab.difficulty == difficulty)

        if category:
            conditions.append(Lab.category == category)

        if created_by:
            conditions.append(Lab.created_by == created_by)

        if search:
            search_filter = or_(
                Lab.title.ilike(f"%{search}%"),
                Lab.description.ilike(f"%{search}%"),
                Lab.slug.ilike(f"%{search}%")
            )
            conditions.append(search_filter)

        if conditions:
            query = query.where(and_(*conditions))

        query = query.order_by(desc(Lab.created_at)).offset(skip).limit(limit)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def has_sessions(db: AsyncSession, lab_id: uuid.UUID) -> bool:
        from backend.app.models.lab import LabSession
        res = await db.execute(select(LabSession.id).where(LabSession.lab_id == lab_id).limit(1))
        return res.scalar_one_or_none() is not None

    @staticmethod
    async def create_lab(db: AsyncSession, lab: Lab) -> Lab:
        db.add(lab)
        await db.commit()
        await db.refresh(lab)
        return lab

    @staticmethod
    async def update_lab(db: AsyncSession, lab: Lab) -> Lab:
        await db.commit()
        await db.refresh(lab)
        return lab

    @staticmethod
    async def delete_lab(db: AsyncSession, lab: Lab) -> None:
        await db.delete(lab)
        await db.commit()

    # -------------------------------------------------------------
    # Templates
    # -------------------------------------------------------------
    @staticmethod
    async def get_template_by_id(db: AsyncSession, template_id: uuid.UUID) -> Optional[LabTemplate]:
        result = await db.execute(select(LabTemplate).where(LabTemplate.id == template_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_template_by_slug(db: AsyncSession, slug: str) -> Optional[LabTemplate]:
        result = await db.execute(select(LabTemplate).where(LabTemplate.slug == slug))
        return result.scalar_one_or_none()

    @staticmethod
    async def list_templates(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 50,
        lab_type: Optional[str] = None,
        category: Optional[str] = None,
        search: Optional[str] = None,
    ) -> Sequence[LabTemplate]:
        query = select(LabTemplate)
        conditions = []

        if lab_type:
            conditions.append(LabTemplate.lab_type == lab_type)

        if category:
            conditions.append(LabTemplate.category == category)

        if search:
            search_filter = or_(
                LabTemplate.title.ilike(f"%{search}%"),
                LabTemplate.description.ilike(f"%{search}%"),
                LabTemplate.slug.ilike(f"%{search}%")
            )
            conditions.append(search_filter)

        if conditions:
            query = query.where(and_(*conditions))

        query = query.order_by(desc(LabTemplate.is_system), desc(LabTemplate.created_at)).offset(skip).limit(limit)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def create_template(db: AsyncSession, template: LabTemplate) -> LabTemplate:
        db.add(template)
        await db.commit()
        await db.refresh(template)
        return template

    @staticmethod
    async def delete_template(db: AsyncSession, template: LabTemplate) -> None:
        await db.delete(template)
        await db.commit()

    # -------------------------------------------------------------
    # Versions
    # -------------------------------------------------------------
    @staticmethod
    async def create_version(db: AsyncSession, version: LabVersion) -> LabVersion:
        db.add(version)
        await db.commit()
        await db.refresh(version)
        return version

    @staticmethod
    async def list_versions(db: AsyncSession, lab_id: uuid.UUID) -> Sequence[LabVersion]:
        result = await db.execute(
            select(LabVersion)
            .where(LabVersion.lab_id == lab_id)
            .order_by(desc(LabVersion.version))
        )
        return result.scalars().all()

    @staticmethod
    async def get_version(db: AsyncSession, lab_id: uuid.UUID, version_num: int) -> Optional[LabVersion]:
        result = await db.execute(
            select(LabVersion)
            .where(and_(LabVersion.lab_id == lab_id, LabVersion.version == version_num))
        )
        return result.scalar_one_or_none()

    # -------------------------------------------------------------
    # Audit Logs
    # -------------------------------------------------------------
    @staticmethod
    async def create_audit_log(db: AsyncSession, log: LabAuditLog) -> LabAuditLog:
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log

    @staticmethod
    async def list_audit_logs(db: AsyncSession, lab_id: uuid.UUID, limit: int = 50) -> Sequence[LabAuditLog]:
        result = await db.execute(
            select(LabAuditLog)
            .where(LabAuditLog.lab_id == lab_id)
            .order_by(desc(LabAuditLog.created_at))
            .limit(limit)
        )
        return result.scalars().all()
