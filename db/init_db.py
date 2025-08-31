import asyncio
import sys
import os
from logging import getLogger, basicConfig, INFO

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

from common.db.session import engine
from common.db.base import Base
# Import all models here so that Base knows about them
from common.models.item import Item
from common.models.repository import Repository

log = getLogger(__name__)

async def init_db():
    async with engine.begin() as conn:
        log.info("Dropping all tables...")
        await conn.run_sync(Base.metadata.drop_all)
        log.info("Creating all tables...")
        await conn.run_sync(Base.metadata.create_all)
        log.info("Tables created.")

if __name__ == "__main__":
    basicConfig(level=INFO)
    asyncio.run(init_db())
