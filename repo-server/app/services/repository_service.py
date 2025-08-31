import os
import uuid
import shutil
import base64
import binascii
from datetime import datetime, timezone
from pathlib import Path
import anyio
import pygit2
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from fastapi import HTTPException

from app.crud import crud_repository
from common.schemas.repository import Repository, RepositoryCreate, RepositoryBase

# Define a permanent base directory for clones
CLONE_BASE_DIR = Path("/tmp/deployer_clones")

async def create_repository(db: AsyncSession, repo_in: RepositoryCreate) -> Repository:
    """
    Business logic to clone a repository, extract metadata, and save it to the DB.
    """
    # 1. Prepare paths and credentials
    repo_path = CLONE_BASE_DIR / str(uuid.uuid4())
    os.makedirs(repo_path, exist_ok=True)

    callbacks = None
    if repo_in.ssh_private_key:
        if not repo_in.repo_url.startswith("git@"):
            raise HTTPException(status_code=400, detail="SSH private key provided, but repo_url is not an SSH URL (e.g., git@github.com:user/repo.git)")
        
        # Decode the base64 encoded key and write it to a temporary file for pygit2
        key_path = repo_path / "id_rsa"
        try:
            decoded_key = base64.b64decode(repo_in.ssh_private_key)
        except binascii.Error:
            raise HTTPException(status_code=400, detail="Invalid base64 encoding for ssh_private_key.")

        with open(key_path, "wb") as f:  # Write in binary mode
            f.write(decoded_key)
        os.chmod(key_path, 0o600)

        credentials = pygit2.Keypair("git", str(key_path.resolve()), "", "")
        callbacks = pygit2.RemoteCallbacks(credentials=credentials)

    try:
        # 2. Run the blocking clone operation in a thread
        repo = await anyio.to_thread.run_sync(
    pygit2.clone_repository,  # The function to run
    repo_in.repo_url,         # first positional argument
    str(repo_path),           # second positional argument
    # No other arguments here - the kwargs need to be handled differently
)
# The 'checkout_branch' and 'callbacks' are now  correctly passed to pygit2.clone_repository

        # 3. Extract commit metadata
        last_commit = repo.head.peel(pygit2.Commit)
        commit_time = datetime.fromtimestamp(last_commit.commit_time, tz=timezone.utc)
# Convert to timezone-naive by replacing with naive datetime
        commit_time_naive = commit_time.replace(tzinfo=None)
        # 4. Prepare data for DB
        repo_data_to_save = RepositoryBase(
            repo_url=repo_in.repo_url,
            branch=repo_in.branch,
            local_path=str(repo_path),
            commit_hash=str(last_commit.id),
            commit_date=commit_time_naive,  # Use naive datetime here
            commit_name=last_commit.message.strip(),
            commit_author={
                "name": last_commit.author.name,
                "email": last_commit.author.email,
            },
        )

        # 5. Save to DB
        return await crud_repository.create_repository(db=db, repository=repo_data_to_save)

    except pygit2.GitError as e:
        # Clean up failed clone
        shutil.rmtree(repo_path)
        raise HTTPException(status_code=400, detail=f"Failed to clone repository: {e}")
    except Exception as e:
        # Clean up for any other error
        shutil.rmtree(repo_path)
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {e}")


async def get_repositories(db: AsyncSession, skip: int, limit: int) -> List[Repository]:
    """
    Retrieve repositories.
    """
    return await crud_repository.get_repositories(db=db, skip=skip, limit=limit)
