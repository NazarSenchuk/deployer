"""
Base service class for all gRPC services
"""
from abc import ABC
from typing import Optional
from utils.git_utils import GitManager
from utils.db_utils import DatabaseManager
from config.settings import Settings


class BaseService(ABC):
    """Base class for all gRPC services with common functionality"""
    
    def __init__(self, git_manager: Optional[GitManager] = None, 
                 db_manager: Optional[DatabaseManager] = None,
                 settings: Optional[Settings] = None):
        """
        Initialize base service with dependencies
        
        Args:
            git_manager: Git operations manager
            db_manager: Database operations manager
            settings: Configuration settings
        """
        self.git_manager = git_manager or GitManager()
        self.db_manager = db_manager or DatabaseManager()
        self.settings = settings or Settings.load()
    
    def validate_repo_id(self, repo_id: str) -> bool:
        """Validate repository ID format"""
        if not repo_id or not isinstance(repo_id, str):
            return False
        # Basic UUID format validation
        import re
        uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        return bool(re.match(uuid_pattern, repo_id, re.IGNORECASE))
    
    def validate_repo_url(self, repo_url: str) -> bool:
        """Validate repository URL format"""
        if not repo_url or not isinstance(repo_url, str):
            return False
        
        # Check if URL is in blocked list
        if repo_url in self.settings.security.blocked_repo_urls:
            return False
        
        # Check if URL is in allowed list (if not empty)
        if self.settings.security.allowed_repo_urls and repo_url not in self.settings.security.allowed_repo_urls:
            return False
        
        # Basic URL validation
        from urllib.parse import urlparse
        try:
            parsed = urlparse(repo_url)
            return parsed.scheme in ['http', 'https', 'git', 'ssh'] and bool(parsed.netloc)
        except:
            return False
    
    def validate_branch_name(self, branch: str) -> bool:
        """Validate branch name format"""
        if not branch or not isinstance(branch, str):
            return False
        
        import re
        # Allow alphanumeric, dots, underscores, hyphens, and slashes
        return bool(re.match(r'^[a-zA-Z0-9._/-]+$', branch))
    
    def get_repo_from_db(self, repo_id: str):
        """Get repository from database with validation"""
        if not self.validate_repo_id(repo_id):
            return None
        
        return self.db_manager.get_repository(repo_id)
    
    def log_operation(self, operation: str, repo_id: str = None, **kwargs):
        """Log service operation"""
        import logging
        logger = logging.getLogger(self.__class__.__name__)
        
        log_data = {
            'operation': operation,
            'service': self.__class__.__name__,
        }
        
        if repo_id:
            log_data['repo_id'] = repo_id
        
        log_data.update(kwargs)
        
        logger.info(f"Operation: {operation} | Service: {self.__class__.__name__} | " + 
                   " | ".join([f"{k}: {v}" for k, v in log_data.items() if k not in ['operation', 'service']]))


