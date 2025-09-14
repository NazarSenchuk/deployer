"""
Configuration management for the gRPC Repository Server
"""
import os
import yaml
from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from pathlib import Path


@dataclass
class ServerConfig:
    """Server configuration settings"""
    host: str = "0.0.0.0"
    port: int = 50051
    max_workers: int = 10
    max_send_message_length: int = 100 * 1024 * 1024  # 100MB
    max_receive_message_length: int = 100 * 1024 * 1024  # 100MB
    so_reuseport: bool = True


@dataclass
class DatabaseConfig:
    """Database configuration settings"""
    url: str = "sqlite:///repos.db"
    pool_size: int = 10
    max_overflow: int = 20
    pool_pre_ping: bool = True
    echo: bool = False


@dataclass
class GitConfig:
    """Git operations configuration settings"""
    base_path: str = "/tmp/repos"
    clone_timeout: int = 300  # 5 minutes
    max_retries: int = 3
    retry_delay: int = 2  # seconds
    enable_ssh: bool = True
    ssh_key_path: Optional[str] = None


@dataclass
class LoggingConfig:
    """Logging configuration settings"""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_path: str = "repo_server.log"
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 5
    enable_console: bool = True
    enable_file: bool = True


@dataclass
class SecurityConfig:
    """Security configuration settings"""
    enable_rate_limiting: bool = True
    max_requests_per_hour: int = 1000
    max_repo_size_mb: int = 1000  # 1GB
    allowed_repo_urls: list = field(default_factory=list)  # Empty means all allowed
    blocked_repo_urls: list = field(default_factory=list)
    enable_ssh_validation: bool = True


@dataclass
class CacheConfig:
    """Caching configuration settings"""
    enable_redis: bool = False
    redis_url: str = "redis://localhost:6379/0"
    default_ttl: int = 3600  # 1 hour
    enable_memory_cache: bool = True
    memory_cache_size: int = 1000


@dataclass
class WatcherConfig:
    """Watcher configuration settings"""
    enabled: bool = True
    period: int = 300  # Check every 5 minutes
    max_concurrent: int = 5


@dataclass
class WebhookConfig:
    """Webhook configuration settings"""
    enabled: bool = True
    secret: str = "your-webhook-secret"
    timeout: int = 30  # seconds


@dataclass
class Settings:
    """Main configuration class"""
    server: ServerConfig = field(default_factory=ServerConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    git: GitConfig = field(default_factory=GitConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)
    watcher: WatcherConfig = field(default_factory=WatcherConfig)
    webhook: WebhookConfig = field(default_factory=WebhookConfig)
    
    # Environment-specific overrides
    environment: str = "development"
    debug: bool = False
    
    @classmethod
    def from_env(cls) -> 'Settings':
        """Create settings from environment variables"""
        settings = cls()
        
        # Server settings
        settings.server.host = os.getenv('SERVER_HOST', settings.server.host)
        settings.server.port = int(os.getenv('SERVER_PORT', str(settings.server.port)))
        settings.server.max_workers = int(os.getenv('MAX_WORKERS', str(settings.server.max_workers)))
        
        # Database settings
        settings.database.url = os.getenv('DATABASE_URL', settings.database.url)
        settings.database.pool_size = int(os.getenv('DB_POOL_SIZE', str(settings.database.pool_size)))
        settings.database.max_overflow = int(os.getenv('DB_MAX_OVERFLOW', str(settings.database.max_overflow)))
        
        # Git settings
        settings.git.base_path = os.getenv('REPO_BASE_PATH', settings.git.base_path)
        settings.git.clone_timeout = int(os.getenv('GIT_CLONE_TIMEOUT', str(settings.git.clone_timeout)))
        settings.git.max_retries = int(os.getenv('GIT_MAX_RETRIES', str(settings.git.max_retries)))
        settings.git.ssh_key_path = os.getenv('SSH_KEY_PATH')
        
        # Logging settings
        settings.logging.level = os.getenv('LOG_LEVEL', settings.logging.level)
        settings.logging.file_path = os.getenv('LOG_FILE', settings.logging.file_path)
        settings.logging.enable_console = os.getenv('LOG_CONSOLE', 'true').lower() == 'true'
        settings.logging.enable_file = os.getenv('LOG_FILE_ENABLED', 'true').lower() == 'true'
        
        # Security settings
        settings.security.enable_rate_limiting = os.getenv('RATE_LIMITING', 'true').lower() == 'true'
        settings.security.max_requests_per_hour = int(os.getenv('MAX_REQUESTS_PER_HOUR', str(settings.security.max_requests_per_hour)))
        settings.security.max_repo_size_mb = int(os.getenv('MAX_REPO_SIZE_MB', str(settings.security.max_repo_size_mb)))
        
        # Cache settings
        settings.cache.enable_redis = os.getenv('REDIS_ENABLED', 'false').lower() == 'true'
        settings.cache.redis_url = os.getenv('REDIS_URL', settings.cache.redis_url)
        
        # Environment
        settings.environment = os.getenv('ENVIRONMENT', 'development')
        settings.debug = os.getenv('DEBUG', 'false').lower() == 'true'
        
        return settings
    
    @classmethod
    def from_yaml(cls, config_path: str) -> 'Settings':
        """Create settings from YAML configuration file"""
        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_file, 'r') as f:
            config_data = yaml.safe_load(f)
        
        settings = cls()
        
        # Override with YAML values
        if 'server' in config_data:
            for key, value in config_data['server'].items():
                if hasattr(settings.server, key):
                    setattr(settings.server, key, value)
        
        if 'database' in config_data:
            for key, value in config_data['database'].items():
                if hasattr(settings.database, key):
                    setattr(settings.database, key, value)
        
        if 'git' in config_data:
            for key, value in config_data['git'].items():
                if hasattr(settings.git, key):
                    setattr(settings.git, key, value)
        
        if 'logging' in config_data:
            for key, value in config_data['logging'].items():
                if hasattr(settings.logging, key):
                    setattr(settings.logging, key, value)
        
        if 'security' in config_data:
            for key, value in config_data['security'].items():
                if hasattr(settings.security, key):
                    setattr(settings.security, key, value)
        
        if 'cache' in config_data:
            for key, value in config_data['cache'].items():
                if hasattr(settings.cache, key):
                    setattr(settings.cache, key, value)
        
        if 'watcher' in config_data:
            for key, value in config_data['watcher'].items():
                if hasattr(settings.watcher, key):
                    setattr(settings.watcher, key, value)
        
        if 'webhook' in config_data:
            for key, value in config_data['webhook'].items():
                if hasattr(settings.webhook, key):
                    setattr(settings.webhook, key, value)
        
        if 'environment' in config_data:
            settings.environment = config_data['environment']
        
        if 'debug' in config_data:
            settings.debug = config_data['debug']
        
        return settings
    
    @classmethod
    def load(cls, config_path: Optional[str] = None) -> 'Settings':
        """Load settings from environment or YAML file"""
        if config_path and Path(config_path).exists():
            return cls.from_yaml(config_path)
        else:
            return cls.from_env()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert settings to dictionary"""
        return {
            'server': {
                'host': self.server.host,
                'port': self.server.port,
                'max_workers': self.server.max_workers,
                'max_send_message_length': self.server.max_send_message_length,
                'max_receive_message_length': self.server.max_receive_message_length,
                'so_reuseport': self.server.so_reuseport,
            },
            'database': {
                'url': self.database.url,
                'pool_size': self.database.pool_size,
                'max_overflow': self.database.max_overflow,
                'pool_pre_ping': self.database.pool_pre_ping,
                'echo': self.database.echo,
            },
            'git': {
                'base_path': self.git.base_path,
                'clone_timeout': self.git.clone_timeout,
                'max_retries': self.git.max_retries,
                'retry_delay': self.git.retry_delay,
                'enable_ssh': self.git.enable_ssh,
                'ssh_key_path': self.git.ssh_key_path,
            },
            'logging': {
                'level': self.logging.level,
                'format': self.logging.format,
                'file_path': self.logging.file_path,
                'max_file_size': self.logging.max_file_size,
                'backup_count': self.logging.backup_count,
                'enable_console': self.logging.enable_console,
                'enable_file': self.logging.enable_file,
            },
            'security': {
                'enable_rate_limiting': self.security.enable_rate_limiting,
                'max_requests_per_hour': self.security.max_requests_per_hour,
                'max_repo_size_mb': self.security.max_repo_size_mb,
                'allowed_repo_urls': self.security.allowed_repo_urls,
                'blocked_repo_urls': self.security.blocked_repo_urls,
                'enable_ssh_validation': self.security.enable_ssh_validation,
            },
            'cache': {
                'enable_redis': self.cache.enable_redis,
                'redis_url': self.cache.redis_url,
                'default_ttl': self.cache.default_ttl,
                'enable_memory_cache': self.cache.enable_memory_cache,
                'memory_cache_size': self.cache.memory_cache_size,
            },
            'environment': self.environment,
            'debug': self.debug,
        }
    
    def validate(self) -> bool:
        """Validate configuration settings"""
        errors = []
        
        # Validate server settings
        if self.server.port < 1 or self.server.port > 65535:
            errors.append("Server port must be between 1 and 65535")
        
        if self.server.max_workers < 1:
            errors.append("Max workers must be at least 1")
        
        # Validate database settings
        if not self.database.url:
            errors.append("Database URL is required")
        
        # Validate git settings
        if not self.git.base_path:
            errors.append("Git base path is required")
        
        if self.git.max_retries < 0:
            errors.append("Git max retries must be non-negative")
        
        # Validate logging settings
        valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if self.logging.level.upper() not in valid_log_levels:
            errors.append(f"Log level must be one of: {valid_log_levels}")
        
        if errors:
            raise ValueError(f"Configuration validation failed: {'; '.join(errors)}")
        
        return True


# Global settings instance
settings = Settings.load()

