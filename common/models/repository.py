from sqlalchemy import Column, Integer, String, TIMESTAMP
from sqlalchemy.dialects.postgresql import JSONB
from common.db.base import Base

class Repository(Base):
    __tablename__ = 'repositories'
    id = Column(Integer, primary_key=True, index=True)
    repo_url = Column(String(255), nullable=False)
    local_path = Column(String(255), nullable=False)
    branch = Column(String(255))
    commit_author = Column(JSONB)
    commit_date = Column(TIMESTAMP)
    commit_hash = Column(String(40))
    commit_name = Column(String, nullable=False)
