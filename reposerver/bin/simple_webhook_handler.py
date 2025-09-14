#!/usr/bin/env python3
"""
Simple HTTP webhook handler using only built-in Python libraries
No external packages required
"""

import json
import hmac
import hashlib
import grpc
import sys
import os
import http.server
import socketserver
import urllib.parse
from typing import Optional

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from generated import repowebhook_pb2
from generated import repowebhook_pb2_grpc
from generated import common_pb2
from config.settings import Settings

class WebhookHandler(http.server.BaseHTTPRequestHandler):
    """Simple HTTP webhook handler"""
    
    def __init__(self, *args, **kwargs):
        self.webhook_stub = None
        self.settings = None
        super().__init__(*args, **kwargs)
    
    def do_POST(self):
        """Handle POST requests to /webhook"""
        if self.path == '/webhook':
            self.handle_webhook()
        else:
            self.send_error(404, "Not Found")
    
    def do_GET(self):
        """Handle GET requests"""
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
            
            # Get signature
            signature = self.headers.get('X-Hub-Signature-256', '')
            
            # Load settings
            if not self.settings:
                self.settings = Settings.load('config.yaml')
            
            # Verify signature
            if not self.verify_signature(payload, signature, self.settings.webhook.secret):
                print("❌ Invalid webhook signature")
                self.send_response(401)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Invalid signature"}).encode())
                return
            
            # Parse JSON
            try:
                webhook_data = json.loads(payload.decode('utf-8'))
            except json.JSONDecodeError:
                print("❌ Invalid JSON payload")
                self.send_response(400)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Invalid JSON"}).encode())
                return
            
            # Extract repository info
            repo_name = webhook_data.get('repository', {}).get('full_name', '')
            ref = webhook_data.get('ref', 'refs/heads/main')
            
            print(f"📦 Received webhook for {repo_name} (ref: {ref})")
            
            # Process webhook via gRPC
            if self.webhook_stub:
                process_request = repowebhook_pb2.ProcessWebhookRequest(
                    repo_id="",  # You'd need to look this up by repo_name
                    payload=json.dumps(webhook_data),
                    signature=signature
                )
                
                process_response = self.webhook_stub.ProcessWebhook(process_request)
                
                if process_response.status == common_pb2.STATUS_SUCCESS:
                    print(f"✅ Webhook processed: {process_response.message}")
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        "status": "success", 
                        "message": process_response.message
                    }).encode())
                else:
                    print(f"⚠️  Webhook processing failed: {process_response.message}")
                    self.send_response(500)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        "status": "error", 
                        "message": process_response.message
                    }).encode())
            else:
                print("❌ gRPC connection not available")
                self.send_response(503)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Service unavailable"}).encode())
                
        except Exception as e:
            print(f"❌ Error processing webhook: {e}")
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Internal server error"}).encode())
    
    def handle_health(self):
        """Handle health check requests"""
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "healthy", 
            "service": "webhook-handler"
        }).encode())
    
    def handle_index(self):
        """Handle index page requests"""
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Repository Server Webhook</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; }
                code { background: #f4f4f4; padding: 2px 4px; border-radius: 3px; }
                .endpoint { background: #e8f4f8; padding: 10px; border-radius: 5px; margin: 10px 0; }
            </style>
        </head>
        <body>
            <h1>Repository Server Webhook Endpoint</h1>
            
            <div class="endpoint">
                <h3>Webhook URL</h3>
                <code>POST /webhook</code>
                <p>Accepts GitHub webhook payloads</p>
            </div>
            
            <div class="endpoint">
                <h3>Health Check</h3>
                <code>GET /health</code>
                <p>Check if the service is running</p>
            </div>
            
            <h3>Configuration</h3>
            <ul>
                <li><strong>Webhook Secret:</strong> <code>your-webhook-secret</code></li>
                <li><strong>gRPC Server:</strong> localhost:50051</li>
            </ul>
            
            <h3>GitHub Setup</h3>
            <ol>
                <li>Use ngrok to expose this server: <code>ngrok http 5000</code></li>
                <li>Add webhook URL to GitHub repository settings</li>
                <li>Set webhook secret to <code>your-webhook-secret</code></li>
                <li>Select "Just the push event"</li>
            </ol>
        </body>
        </html>
        """
        
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        self.wfile.write(html.encode())
    
    def verify_signature(self, payload, signature, secret):
        """Verify webhook signature"""
        if not signature:
            return False
        
        # Remove 'sha256=' prefix if present
        if signature.startswith('sha256='):
            signature = signature[7:]
        
        # Create expected signature
        expected_signature = hmac.new(
            secret.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)
    
    def log_message(self, format, *args):
        """Override to customize logging"""
        print(f"HTTP: {format % args}")

def init_grpc_connection():
    """Initialize gRPC connection"""
    try:
        channel = grpc.insecure_channel('localhost:50051')
        webhook_stub = repowebhook_pb2_grpc.RepoWebhookServiceStub(channel)
        print("✅ Connected to gRPC server")
        return webhook_stub
    except Exception as e:
        print(f"❌ Failed to connect to gRPC server: {e}")
        return None

def main():
    """Main function"""
    print("🌐 Starting Simple Webhook Handler")
    print("=" * 50)
    
    # Initialize gRPC connection
    webhook_stub = init_grpc_connection()
    if not webhook_stub:
        print("❌ Failed to connect to gRPC server. Please start the main server first:")
        print("   python src/server.py")
        return
    
    # Set up handler with gRPC connection
    class HandlerWithGRPC(WebhookHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.webhook_stub = webhook_stub
    
    # Start HTTP server
    PORT = 5000
    with socketserver.TCPServer(("", PORT), HandlerWithGRPC) as httpd:
        print(f"✅ Webhook handler ready!")
        print(f"📡 Webhook URL: http://localhost:{PORT}/webhook")
        print(f"🏥 Health check: http://localhost:{PORT}/health")
        print(f"🌐 Web interface: http://localhost:{PORT}/")
        print(f"🔑 Webhook secret: your-webhook-secret")
        print("\n💡 To test with GitHub:")
        print("1. Use ngrok: ngrok http 5000")
        print("2. Add webhook URL to GitHub repository settings")
        print("3. Set webhook secret to 'your-webhook-secret'")
        print("4. Push changes to trigger webhook")
        print("\nPress Ctrl+C to stop")
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n⏹️  Shutting down webhook handler...")
            httpd.shutdown()

if __name__ == "__main__":
    main()
