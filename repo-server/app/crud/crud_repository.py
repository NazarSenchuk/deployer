from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from common.models.repository import Repository
from common.schemas.repository import RepositoryBase

async def create_repository(db: AsyncSession, repository: RepositoryBase) -> Repository:
    db_repository = Repository(**repository.dict())
    db.add(db_repository)
    await db.commit()
    await db.refresh(db_repository)
    return db_repository

async def get_repositories(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[Repository]:
    result = await db.execute(select(Repository).offset(skip).limit(limit))
    return result.scalars().all()
