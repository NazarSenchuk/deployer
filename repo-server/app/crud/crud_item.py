from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from common.models.item import Item
from common.schemas.item import ItemCreate

async def create_item(db: AsyncSession, item: ItemCreate) -> Item:
    db_item = Item(**item.dict())
    db.add(db_item)
    await db.commit()
    await db.refresh(db_item)
    return db_item

async def get_items(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[Item]:
    result = await db.execute(select(Item).offset(skip).limit(limit))
    return result.scalars().all()
