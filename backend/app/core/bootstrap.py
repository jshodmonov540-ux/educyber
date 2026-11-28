import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal
from backend.app.core.security import hash_password
from backend.app.core.logging import logger
from backend.app.models.user import User, UserRole


async def bootstrap_admin(db: AsyncSession) -> bool:
    """
    Ensure initial platform administrator exists.
    Idempotent: will not overwrite or corrupt existing administrator account.
    """
    admin_email = settings.FIRST_SUPERUSER_EMAIL.strip().lower()
    
    result = await db.execute(select(User).where(User.email == admin_email))
    existing_admin = result.scalar_one_or_none()
    
    if existing_admin:
        logger.info(f"Administrator account [{admin_email}] already initialized.")
        return False
        
    logger.info(f"Creating initial master administrator [{admin_email}]...")
    hashed = hash_password(settings.FIRST_SUPERUSER_PASSWORD)
    
    admin_user = User(
        email=admin_email,
        hashed_password=hashed,
        full_name=settings.FIRST_SUPERUSER_FULL_NAME,
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
        preferences={"theme": "dark", "is_superadmin": True}
    )
    
    db.add(admin_user)
    await db.commit()
    logger.info(f"Master administrator [{admin_email}] created successfully.")
    return True


async def main():
    async with AsyncSessionLocal() as session:
        await bootstrap_admin(session)


if __name__ == "__main__":
    asyncio.run(main())
