from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.api import deps
from app.services import repository_service
from common.schemas import repository as repository_schema

router = APIRouter()

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.api import deps
from app.services import repository_service
from common.schemas import repository as repository_schema

router = APIRouter()

@router.post("/", response_model=repository_schema.Repository)
async def create_repository(
    *,
    db: AsyncSession = Depends(deps.get_db),
    repo_in: repository_schema.RepositoryCreate,
):
    """
    Clone a repository, extract its metadata, and save it to the database.
    """
    repo = await repository_service.create_repository(db=db, repo_in=repo_in)
    return repo

@router.get("/", response_model=List[repository_schema.Repository])
async def read_repositories(
    db: AsyncSession = Depends(deps.get_db),
    skip: int = 0,
    limit: int = 100,
):
    """
    Retrieve all repository records from the database.
    """
    repos = await repository_service.get_repositories(db, skip=skip, limit=limit)
    return repos
