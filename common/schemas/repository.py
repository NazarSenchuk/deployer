from pydantic import BaseModel
from datetime import datetime
from typing import Dict, Optional

# Schema for receiving data via API
class RepositoryCreate(BaseModel):
    repo_url: str
    branch: str
    ssh_private_key: Optional[str] = None

# Base schema for data stored in DB and returned by API
class RepositoryBase(BaseModel):
    repo_url: str
    local_path: str
    branch: Optional[str] = None
    commit_author: Optional[Dict[str, str]] = None
    commit_date: Optional[datetime] = None
    commit_hash: Optional[str] = None
    commit_name: str

# Schema for returning data from the API
class Repository(RepositoryBase):
    id: int

    class Config:
        from_attributes = True
