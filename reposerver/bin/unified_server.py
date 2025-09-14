#!/usr/bin/env python3
"""
Unified Repository Server with integrated webhook gateway
Single command to run both gRPC server and HTTP webhook gateway
"""

import os
import sys
import time
import signal
import threading
import logging
import argparse
from concurrent import futures
import grpc
import http.server
import socketserver
from typing import Optional

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
# Add the root directory to Python path for generated modules
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import gRPC modules
from generated import repoconnect_pb2_grpc
from generated import repodelete_pb2_grpc
from generated import repofetch_pb2_grpc
from generated import reporeader_pb2_grpc
from generated import repowatcher_pb2_grpc
from generated import repowebhook_pb2_grpc

# Import services and configuration
from services.service_factory import ServiceFactory
from config.settings import Settings
from utils.watcher_manager import get_watcher_manager
from utils.production_webhook_handler import get_production_webhook_handler
from utils.git_utils import GitManager
from utils.db_utils import DatabaseManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('repo_server.log')
    ]
)
logger = logging.getLogger(__name__)

class UnifiedRepoServer:
    """Unified server that runs both gRPC server and HTTP webhook gateway"""
    
    def __init__(self, settings: Settings = None, config_path: str = None):
        """Initialize the unified server"""
        self.settings = settings or Settings.load(config_path or 'config.yaml')
        self.grpc_server = None
        self.http_server = None
        self.watcher_manager = None
        self.webhook_handler = None
        self.is_shutting_down = False
        
        # Initialize components
        self._initialize_components()
        
        # Set up signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _initialize_components(self):
        """Initialize all server components"""
        logger.info("Initializing unified server components...")
        
        # Initialize service factory
        self.service_factory = ServiceFactory(self.settings)
        
        # Initialize services
        self.services = self.service_factory.create_all_services()
        logger.info(f"Initialized {len(self.services)} gRPC services")
        
        # Initialize watcher manager
        self.watcher_manager = get_watcher_manager(
            self.settings,
            self.service_factory.git_manager,
            self.service_factory.db_manager
        )
        
        # Initialize webhook handler
        self.webhook_handler = get_production_webhook_handler(
            self.settings,
            self.service_factory.git_manager,
            self.service_factory.db_manager
        )
        
        logger.info("All components initialized successfully")
    
    def start_grpc_server(self):
        """Start the gRPC server"""
        logger.info("Starting gRPC server...")
        
        # Create gRPC server
        self.grpc_server = grpc.server(
            futures.ThreadPoolExecutor(max_workers=self.settings.server.max_workers)
        )
        
        # Register services
        self._register_grpc_services()
        
        # Start server
        self.grpc_server.add_insecure_port(f"{self.settings.server.host}:{self.settings.server.port}")
        self.grpc_server.start()
        
        logger.info(f"gRPC server started on {self.settings.server.host}:{self.settings.server.port}")
    
    def start_http_gateway(self):
        """Start the HTTP webhook gateway"""
        logger.info("Starting HTTP webhook gateway...")
        
        # Create HTTP handler with dependencies
        webhook_handler = self.webhook_handler
        settings = self.settings
        
        class WebhookHandler(http.server.BaseHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                self.webhook_handler = webhook_handler
                self.settings = settings
                super().__init__(*args, **kwargs)
            
            def do_POST(self):
                if self.path == '/webhook':
                    self.handle_webhook()
                else:
                    self.send_error(404, "Not Found")
            
            def do_GET(self):
                if self.path == '/health':
                    self.handle_health()
                elif self.path == '/':
                    self.handle_index()
                else:
                    self.send_error(404, "Not Found")
            
            def handle_webhook(self):
                """Handle webhook requests"""
                try:
                    # Get content length
                    content_length = int(self.headers.get('Content-Length', 0))
                    
                    # Read payload
                    payload = self.rfile.read(content_length)
                    
                    # Get headers
                    signature = self.headers.get('X-Hub-Signature-256', '')
                    event_type = self.headers.get('X-GitHub-Event', 'push')
                    client_ip = self.client_address[0]
                    
                    # Parse JSON
                    webhook_data = json.loads(payload.decode('utf-8'))
                    repo_name = webhook_data.get('repository', {}).get('full_name', '')
                    
                    if not repo_name:
                        self.send_response(400)
                        self.send_header('Content-type', 'application/json')
                        self.end_headers()
                        self.wfile.write(json.dumps({"error": "No repository name"}).encode())
                        return
                    
                    # Find repository
                    repo_id = self.webhook_handler.find_repository_by_github_name(repo_name)
                    if not repo_id:
                        self.send_response(404)
                        self.send_header('Content-type', 'application/json')
                        self.end_headers()
                        self.wfile.write(json.dumps({"error": "Repository not found"}).encode())
                        return
                    
                    # Process webhook
                    result = self.webhook_handler.process_webhook(
                        repo_id=repo_id,
                        payload=json.dumps(webhook_data),
                        signature=signature,
                        client_ip=client_ip,
                        event_type=event_type
                    )
                    
                    # Send response
                    self.send_response(result['status_code'])
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps(result).encode())
                    
                except Exception as e:
                    logger.error(f"Error processing webhook: {e}")
                    self.send_response(500)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": str(e)}).encode())
            
            def handle_health(self):
                """Handle health check"""
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "healthy",
                    "grpc_server": "running",
                    "webhook_gateway": "running"
                }).encode())
            
            def handle_index(self):
                """Handle index page"""
                html = """
                <!DOCTYPE html>
                <html>
                <head><title>Repository Server</title></head>
                <body>
                    <h1>🚀 Repository Server</h1>
                    <p>gRPC Server: Running on port 50051</p>
                    <p>Webhook Gateway: Running on port 5000</p>
                    <p>Health Check: <a href="/health">/health</a></p>
                </body>
                </html>
                """
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.end_headers()
                self.wfile.write(html.encode())
        
        # Set up handler with dependencies
        class HandlerWithDeps(WebhookHandler):
            def __init__(self, *args, **kwargs):
                self.webhook_handler = self.webhook_handler
                self.settings = self.settings
                super().__init__(*args, **kwargs)
        
        # Start HTTP server
        self.http_server = socketserver.TCPServer(("", 5000), HandlerWithDeps)
        
        # Start in separate thread
        http_thread = threading.Thread(target=self.http_server.serve_forever, daemon=True)
        http_thread.start()
        
        logger.info("HTTP webhook gateway started on port 5000")
    
    def _register_grpc_services(self):
        """Register all gRPC services"""
        logger.info("Registering gRPC services...")
        
        # Register services
        repoconnect_pb2_grpc.add_RepoConnectServiceServicer_to_server(
            self.services['connect'], self.grpc_server
        )
        repodelete_pb2_grpc.add_RepoDeleteServiceServicer_to_server(
            self.services['delete'], self.grpc_server
        )
        repofetch_pb2_grpc.add_RepoFetchServiceServicer_to_server(
            self.services['fetch'], self.grpc_server
        )
        reporeader_pb2_grpc.add_RepoReaderServiceServicer_to_server(
            self.services['reader'], self.grpc_server
        )
        repowatcher_pb2_grpc.add_RepoWatcherServiceServicer_to_server(
            self.services['watcher'], self.grpc_server
        )
        repowebhook_pb2_grpc.add_RepoWebhookServiceServicer_to_server(
            self.services['webhook'], self.grpc_server
        )
        
        logger.info("All gRPC services registered")
    
    def start_watcher(self):
        """Start the watcher manager"""
        if self.watcher_manager:
            self.watcher_manager.start()
            logger.info("Watcher manager started")
    
    def start(self):
        """Start all server components"""
        logger.info("🚀 Starting Unified Repository Server")
        logger.info("=" * 50)
        
        try:
            # Start gRPC server
            self.start_grpc_server()
            
            # Start HTTP gateway
            self.start_http_gateway()
            
            # Start watcher
            self.start_watcher()
            
            logger.info("✅ All services started successfully!")
            logger.info(f"📡 gRPC Server: {self.settings.server.host}:{self.settings.server.port}")
            logger.info(f"🌐 Webhook Gateway: http://localhost:5000/webhook")
            logger.info(f"🏥 Health Check: http://localhost:5000/health")
            logger.info(f"👀 Watcher: Every {self.settings.watcher.period} seconds")
            logger.info("Press Ctrl+C to stop")
            
            # Keep running
            self._keep_alive()
            
        except Exception as e:
            logger.error(f"Failed to start server: {e}")
            self.stop()
            raise
    
    def _keep_alive(self):
        """Keep the server running"""
        try:
            while not self.is_shutting_down:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
            self.stop()
    
    def stop(self):
        """Stop all server components"""
        if self.is_shutting_down:
            return
        
        logger.info("🛑 Stopping unified server...")
        self.is_shutting_down = True
        
        # Stop watcher
        if self.watcher_manager:
            self.watcher_manager.stop()
            logger.info("Watcher manager stopped")
        
        # Stop HTTP server
        if self.http_server:
            self.http_server.shutdown()
            logger.info("HTTP gateway stopped")
        
        # Stop gRPC server
        if self.grpc_server:
            self.grpc_server.stop(grace=5)
            logger.info("gRPC server stopped")
        
        logger.info("✅ All services stopped")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, shutting down...")
        self.stop()
        sys.exit(0)

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Unified Repository Server')
    parser.add_argument('--config', default='config.yaml', help='Configuration file path')
    parser.add_argument('--host', help='gRPC server host (overrides config)')
    parser.add_argument('--port', type=int, help='gRPC server port (overrides config)')
    parser.add_argument('--webhook-port', type=int, default=5000, help='HTTP webhook gateway port')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    
    args = parser.parse_args()
    
    # Load settings
    settings = Settings.load(args.config)
    
    # Override with command line arguments
    if args.host:
        settings.server.host = args.host
    if args.port:
        settings.server.port = args.port
    if args.debug:
        settings.debug = True
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Create and start server
    server = UnifiedRepoServer(settings)
    server.start()

if __name__ == "__main__":
    import json
    main()
