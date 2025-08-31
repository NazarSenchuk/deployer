from pydantic import BaseModel
from datetime import datetime
from typing import Dict, Optional

class RepositoryBase(BaseModel):
    repo_url: str
    branch: Optional[str] = None
    commit_author: Optional[Dict[str, str]] = None
    commit_date: Optional[datetime] = None
    commit_hash: Optional[str] = None
    commit_name: str

class RepositoryCreate(RepositoryBase):
    pass

class Repository(RepositoryBase):
    id: int

    class Config:
        from_attributes = True
