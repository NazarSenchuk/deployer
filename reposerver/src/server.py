#!/usr/bin/env python3

from concurrent import futures
import grpc
import logging
import signal
import sys
import time
from typing import List, Dict, Any
import os

# Add the parent directory to the Python path to find generated modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import generated gRPC modules
from generated import repoconnect_pb2_grpc
from generated import repodelete_pb2_grpc
from generated import repofetch_pb2_grpc
from generated import reporeader_pb2_grpc
from generated import repowatcher_pb2_grpc
from generated import repowebhook_pb2_grpc

# Import service factory and configuration
from services.service_factory import ServiceFactory
from config.settings import Settings
from utils.watcher_manager import get_watcher_manager

class RepoServer:
    """Main gRPC server class with graceful shutdown support"""
    
    def __init__(self, settings: Settings = None, config_path: str = None):
        """
        Initialize the gRPC server
        
        Args:
            settings: Configuration settings
            config_path: Path to configuration file
        """
        self.settings = settings or Settings.load(config_path or 'config.yaml')
        self.server = None
        self.is_shutting_down = False
        
        # Configure logging first
        self._configure_logging()
        
        # Initialize service factory
        self.service_factory = ServiceFactory(self.settings)
        
        # Initialize services
        self.services = self._initialize_services()
        
        # Initialize watcher manager
        self.watcher_manager = get_watcher_manager(
            self.settings, 
            self.service_factory.git_manager, 
            self.service_factory.db_manager
        )
        
        # Set up signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _configure_logging(self):
        """Configure logging based on settings"""
        handlers = []
        
        if self.settings.logging.enable_console:
            handlers.append(logging.StreamHandler(sys.stdout))
        
        if self.settings.logging.enable_file:
            handlers.append(logging.FileHandler(self.settings.logging.file_path))
        
        logging.basicConfig(
            level=getattr(logging, self.settings.logging.level.upper()),
            format=self.settings.logging.format,
            handlers=handlers
        )
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Logging configured - Level: {self.settings.logging.level}")
    
    def _initialize_services(self) -> Dict[str, Any]:
        """Initialize all service implementations using service factory"""
        self.logger.info("Initializing services...")
        
        services = self.service_factory.create_all_services()
        
        self.logger.info(f"Initialized {len(services)} services: {list(services.keys())}")
        return services
    
    def _register_services(self, server: grpc.Server):
        """Register all services with the gRPC server"""
        self.logger.info("Registering services with gRPC server...")
        
        # Connect Service
        repoconnect_pb2_grpc.add_RepoConnectServiceServicer_to_server(
            self.services['connect'], server
        )
        
        # Delete Service
        repodelete_pb2_grpc.add_RepoDeleteServiceServicer_to_server(
            self.services['delete'], server
        )
        
        # Fetch Service
        repofetch_pb2_grpc.add_RepoFetchServiceServicer_to_server(
            self.services['fetch'], server
        )
        
        # Reader Service
        reporeader_pb2_grpc.add_RepoReaderServiceServicer_to_server(
            self.services['reader'], server
        )
        
        # Watcher Service
        repowatcher_pb2_grpc.add_RepoWatcherServiceServicer_to_server(
            self.services['watcher'], server
        )
        
        # Webhook Service
        repowebhook_pb2_grpc.add_RepoWebhookServiceServicer_to_server(
            self.services['webhook'], server
        )
        
        self.logger.info("All services registered successfully")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        if self.is_shutting_down:
            return
        
        self.is_shutting_down = True
        self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        
        # Stop watcher manager
        if hasattr(self, 'watcher_manager'):
            self.logger.info("Stopping watcher manager...")
            self.watcher_manager.stop()
            self.logger.info("Watcher manager stopped")
        
        if self.server:
            # Stop accepting new connections
            self.server.stop(5)  # 5 second grace period
            self.logger.info("gRPC server stopped")
        
        sys.exit(0)
    
    def start(self):
        """Start the gRPC server"""
        try:
            # Create server with thread pool
            self.server = grpc.server(
                futures.ThreadPoolExecutor(max_workers=self.settings.server.max_workers),
                options=[
                    ('grpc.max_send_message_length', self.settings.server.max_send_message_length),
                    ('grpc.max_receive_message_length', self.settings.server.max_receive_message_length),
                    ('grpc.so_reuseport', 1 if self.settings.server.so_reuseport else 0),
                ]
            )
            
            # Register services
            self._register_services(self.server)
            
            # Add health check service (optional)
            self._add_health_check()
            
            # Start listening on port
            server_address = f'{self.settings.server.host}:{self.settings.server.port}'
            self.server.add_insecure_port(server_address)
            
            # Start the server
            self.server.start()
            self.logger.info(f"Server started on {server_address}")
            self.logger.info(f"Max workers: {self.settings.server.max_workers}")
            self.logger.info(f"Environment: {self.settings.environment}")
            self.logger.info(f"Debug mode: {self.settings.debug}")
            self.logger.info("Services available:")
            self.logger.info("  - RepoConnectService")
            self.logger.info("  - RepoDeleteService") 
            self.logger.info("  - RepoFetchService")
            self.logger.info("  - RepoReaderService")
            self.logger.info("  - RepoWatcherService")
            self.logger.info("  - RepoWebhookService")
            
            # Start watcher manager
            self.watcher_manager.start()
            
            # Keep server running
            self._wait_for_termination()
            
        except Exception as e:
            self.logger.error(f"Failed to start server: {e}")
            self.stop()
            raise
    
    def _add_health_check(self):
        """Add basic health check functionality"""
        # This would require health.proto from gRPC health checking
        # For now, we'll just log that health checks aren't implemented
        self.logger.info("Health check service not implemented (requires health.proto)")
    
    def _wait_for_termination(self):
        """Wait for server termination with health checks"""
        try:
            while not self.is_shutting_down:
                time.sleep(1)
                # Optional: Add periodic health logging here
                if int(time.time()) % 30 == 0:  # Every 30 seconds
                    self.logger.debug("Server is running...")
                    
        except KeyboardInterrupt:
            self.logger.info("Keyboard interrupt received")
            self.stop()
        except Exception as e:
            self.logger.error(f"Unexpected error in server loop: {e}")
            self.stop()
    
    def stop(self, grace_period: int = 5):
        """Stop the server gracefully"""
        if self.server:
            self.logger.info(f"Stopping server with {grace_period}s grace period...")
            self.server.stop(grace_period)
            self.server.wait_for_termination()
            self.logger.info("Server stopped completely")
    
    def get_server_info(self) -> dict:
        """Get server information for monitoring"""
        return {
            "host": self.settings.server.host,
            "port": self.settings.server.port,
            "max_workers": self.settings.server.max_workers,
            "is_running": self.server is not None,
            "services_count": len(self.services),
            "environment": self.settings.environment,
            "debug": self.settings.debug,
            "service_info": self.service_factory.get_service_info()
        }


def main():
    """Main entry point for the repo server"""
    print("=" * 50)
    print("       gRPC Repository Server")
    print("=" * 50)
    
    # Parse command line arguments
    import argparse
    parser = argparse.ArgumentParser(description='gRPC Repository Server')
    parser.add_argument('--config', default='config.yaml', help='Path to configuration file')
    parser.add_argument('--host', help='Server host address (overrides config)')
    parser.add_argument('--port', type=int, help='Server port (overrides config)')
    parser.add_argument('--workers', type=int, help='Max worker threads (overrides config)')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging (overrides config)')
    parser.add_argument('--env', help='Environment (development, staging, production)')
    
    args = parser.parse_args()
    
    # Load settings
    settings = Settings.load(args.config)
    
    # Override with command line arguments
    if args.host:
        settings.server.host = args.host
    if args.port:
        settings.server.port = args.port
    if args.workers:
        settings.server.max_workers = args.workers
    if args.debug:
        settings.debug = True
        settings.logging.level = 'DEBUG'
    if args.env:
        settings.environment = args.env
    
    # Validate settings
    try:
        settings.validate()
    except ValueError as e:
        print(f"Configuration error: {e}")
        return 1
    
    # Create and start server
    server = RepoServer(settings=settings)
    
    try:
        server.start()
    except Exception as e:
        print(f"Server failed to start: {e}")
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())