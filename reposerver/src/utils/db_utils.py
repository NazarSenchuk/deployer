from sqlalchemy import create_engine, Column, String, DateTime, JSON, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os

Base = declarative_base()

class Repository(Base):
    __tablename__ = 'repositories'
    
    repo_id = Column(String, primary_key=True)
    repo_url = Column(String, nullable=False)
    branch = Column(String, nullable=False)
    repo_type = Column(String, nullable=False)
    local_path = Column(String, nullable=False)
    last_commit = Column(String)
    watch_mode = Column(String, default="none")  # "none", "watcher", "webhook"
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    repo_metadata = Column(JSON)  # For additional info

class DatabaseManager:
    def __init__(self, db_url="sqlite:///repos.db"):
        self.engine = create_engine(db_url)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
    
    def add_repository(self, repo_id, repo_url, branch, repo_type, local_path, last_commit=None, metadata=None):
        session = self.Session()
        try:
            repo = Repository(
                repo_id=repo_id,
                repo_url=repo_url,
                branch=branch,
                repo_type=repo_type,
                local_path=local_path,
                last_commit=last_commit,
                repo_metadata=metadata
            )
            session.add(repo)
            session.commit()
            return repo
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_repository(self, repo_id):
        session = self.Session()
        try:
            return session.query(Repository).filter_by(repo_id=repo_id).first()
        finally:
            session.close()
    
    def delete_repository(self, repo_id: str) -> bool:
        """Delete a repository from database"""
        session = self.Session()
        try:
            repo = session.query(Repository).filter_by(repo_id=repo_id).first()
            if repo:
                session.delete(repo)
                session.commit()
                return True
            return False
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    
    def repository_exists(self, repo_id: str) -> bool:
        """
        Check if a repository exists in the database
        """
        session = self.Session()
        try:
            return session.query(Repository).filter_by(repo_id=repo_id).count() > 0
        finally:
            session.close()
    
    def update_repository_commit(self, repo_id: str, last_commit: str, metadata: dict = None):
        """Update repository's last commit and metadata"""
        session = self.Session()
        try:
            repo = session.query(Repository).filter_by(repo_id=repo_id).first()
            if repo:
                repo.last_commit = last_commit
                if metadata:
                    repo.repo_metadata = metadata
                repo.updated_at = datetime.utcnow()
                session.commit()
                return True
            return False
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()
    
    def get_repositories_by_watch_mode(self, watch_mode: str):
        """Get all repositories with specific watch mode"""
        session = self.Session()
        try:
            return session.query(Repository).filter_by(
                watch_mode=watch_mode, 
                is_active=True
            ).all()
        finally:
            session.close()
    
    def update_repository_watch_mode(self, repo_id: str, watch_mode: str):
        """Update repository watch mode"""
        session = self.Session()
        try:
            repo = session.query(Repository).filter_by(repo_id=repo_id).first()
            if repo:
                repo.watch_mode = watch_mode
                repo.updated_at = datetime.utcnow()
                session.commit()
                return True
            return False
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()