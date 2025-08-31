from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.crud import crud_item
from common.schemas.item import Item, ItemCreate

async def create_item(db: AsyncSession, item_in: ItemCreate) -> Item:
    """
    Create an item.
    This is where business logic would go.
    For example, sending a notification, etc.
    """
    return await crud_item.create_item(db=db, item=item_in)

async def get_items(db: AsyncSession, skip: int, limit: int) -> List[Item]:
    """
    Retrieve items.
    """
    return await crud_item.get_items(db=db, skip=skip, limit=limit)
