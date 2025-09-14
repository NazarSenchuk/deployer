"""
Service Factory for creating and managing gRPC services
"""
from typing import Dict, Any, Optional
from config.settings import Settings
from utils.git_utils import GitManager
from utils.db_utils import DatabaseManager
from services.base_service import BaseService
from services.connect_service import ConnectService
from services.delete_service import DeleteService
from services.fetch_service import FetchService
from services.reader_service import ReaderService
from services.simple_watcher_service import SimpleWatcherService
from services.simple_webhook_service import SimpleWebhookService


class ServiceFactory:
    """Factory class for creating and managing gRPC services"""
    
    def __init__(self, settings: Optional[Settings] = None):
        """
        Initialize service factory
        
        Args:
            settings: Configuration settings
        """
        self.settings = settings or Settings.load()
        self._git_manager: Optional[GitManager] = None
        self._db_manager: Optional[DatabaseManager] = None
        self._services: Dict[str, BaseService] = {}
    
    @property
    def git_manager(self) -> GitManager:
        """Get or create GitManager instance"""
        if self._git_manager is None:
            self._git_manager = GitManager(
                base_dir=self.settings.git.base_path
            )
        return self._git_manager
    
    @property
    def db_manager(self) -> DatabaseManager:
        """Get or create DatabaseManager instance"""
        if self._db_manager is None:
            self._db_manager = DatabaseManager(
                db_url=self.settings.database.url
            )
        return self._db_manager
    
    def create_connect_service(self) -> ConnectService:
        """Create ConnectService instance"""
        if 'connect' not in self._services:
            self._services['connect'] = ConnectService(
                git_manager=self.git_manager,
                db_manager=self.db_manager,
                settings=self.settings
            )
        return self._services['connect']
    
    def create_delete_service(self) -> DeleteService:
        """Create DeleteService instance"""
        if 'delete' not in self._services:
            self._services['delete'] = DeleteService(
                git_manager=self.git_manager,
                db_manager=self.db_manager,
                settings=self.settings
            )
        return self._services['delete']
    
    def create_fetch_service(self) -> FetchService:
        """Create FetchService instance"""
        if 'fetch' not in self._services:
            self._services['fetch'] = FetchService(
                git_manager=self.git_manager,
                db_manager=self.db_manager,
                settings=self.settings
            )
        return self._services['fetch']
    
    def create_reader_service(self) -> ReaderService:
        """Create ReaderService instance"""
        if 'reader' not in self._services:
            self._services['reader'] = ReaderService(
                git_manager=self.git_manager,
                db_manager=self.db_manager,
                settings=self.settings
            )
        return self._services['reader']
    
    def create_watcher_service(self) -> SimpleWatcherService:
        """Create SimpleWatcherService instance"""
        if 'watcher' not in self._services:
            self._services['watcher'] = SimpleWatcherService(
                git_manager=self.git_manager,
                db_manager=self.db_manager,
                settings=self.settings
            )
        return self._services['watcher']
    
    def create_webhook_service(self) -> SimpleWebhookService:
        """Create SimpleWebhookService instance"""
        if 'webhook' not in self._services:
            self._services['webhook'] = SimpleWebhookService(
                git_manager=self.git_manager,
                db_manager=self.db_manager,
                settings=self.settings
            )
        return self._services['webhook']
    
    def get_all_services(self) -> Dict[str, BaseService]:
        """Get all created services"""
        return self._services.copy()
    
    def create_all_services(self) -> Dict[str, BaseService]:
        """Create all services at once"""
        services = {
            'connect': self.create_connect_service(),
            'delete': self.create_delete_service(),
            'fetch': self.create_fetch_service(),
            'reader': self.create_reader_service(),
            'watcher': self.create_watcher_service(),
            'webhook': self.create_webhook_service(),
        }
        return services
    
    def get_service(self, service_name: str) -> Optional[BaseService]:
        """Get a specific service by name"""
        return self._services.get(service_name)
    
    def reset_services(self):
        """Reset all services (useful for testing)"""
        self._services.clear()
        self._git_manager = None
        self._db_manager = None
    
    def get_service_info(self) -> Dict[str, Any]:
        """Get information about all services"""
        return {
            'total_services': len(self._services),
            'services': list(self._services.keys()),
            'git_manager_initialized': self._git_manager is not None,
            'db_manager_initialized': self._db_manager is not None,
            'settings': {
                'environment': self.settings.environment,
                'debug': self.settings.debug,
                'git_base_path': self.settings.git.base_path,
                'database_url': self.settings.database.url,
            }
        }


# Global service factory instance
service_factory = ServiceFactory()

