from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.api import deps
from app.services import item_service
from common.schemas import item as item_schema

router = APIRouter()

@router.post("/", response_model=item_schema.Item)
async def create_item(
    *,
    db: AsyncSession = Depends(deps.get_db),
    item_in: item_schema.ItemCreate,
):
    item = await item_service.create_item(db=db, item_in=item_in)
    return item

@router.get("/", response_model=List[item_schema.Item])
async def read_items(
    db: AsyncSession = Depends(deps.get_db),
    skip: int = 0,
    limit: int = 100,
):
    items = await item_service.get_items(db, skip=skip, limit=limit)
    return items
