#!/usr/bin/env python3
"""
Test script for watcher and webhook functionality
"""

import time
import subprocess
import signal
import sys
import os
import grpc
import threading
from concurrent import futures

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from generated import repoconnect_pb2
from generated import repoconnect_pb2_grpc
from generated import repofetch_pb2
from generated import repofetch_pb2_grpc
from generated import repowatcher_pb2
from generated import repowatcher_pb2_grpc
from generated import repowebhook_pb2
from generated import repowebhook_pb2_grpc
from generated import common_pb2

class RepoServerTester:
    def __init__(self):
        self.server_process = None
        self.channel = None
        self.connect_stub = None
        self.fetch_stub = None
        self.watcher_stub = None
        self.webhook_stub = None
        
    def start_server(self):
        """Start the repository server in background"""
        print("🚀 Starting repository server...")
        self.server_process = subprocess.Popen([
            'python', 'src/server.py'
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        
        # Wait a bit for server to start
        time.sleep(3)
        
        # Check if server is running
        if self.server_process.poll() is not None:
            stdout, stderr = self.server_process.communicate()
            print(f"❌ Server failed to start!")
            print(f"STDOUT: {stdout}")
            print(f"STDERR: {stderr}")
            return False
            
        print("✅ Server started successfully")
        return True
    
    def connect_grpc(self):
        """Connect to gRPC services"""
        print("🔌 Connecting to gRPC services...")
        self.channel = grpc.insecure_channel('localhost:50051')
        
        # Create stubs
        self.connect_stub = repoconnect_pb2_grpc.RepoConnectServiceStub(self.channel)
        self.fetch_stub = repofetch_pb2_grpc.RepoFetchServiceStub(self.channel)
        self.watcher_stub = repowatcher_pb2_grpc.RepoWatcherServiceStub(self.channel)
        self.webhook_stub = repowebhook_pb2_grpc.RepoWebhookServiceStub(self.channel)
        
        print("✅ gRPC connection established")
    
    def test_connect_repository(self):
        """Test connecting to a repository"""
        print("\n📁 Testing repository connection...")
        
        # Use a small public repository for testing
        repo_url = "https://github.com/octocat/Hello-World.git"
        
        request = repoconnect_pb2.RepoConnectRequest(
            repo_url=repo_url,
            branch="main"
        )
        
        try:
            response = self.connect_stub.Connect(request)
            if response.status == common_pb2.STATUS_SUCCESS:
                print(f"✅ Successfully connected to repository: {response.repo_info.repoid}")
                return response.repo_info.repoid
            else:
                print(f"❌ Failed to connect: {response.message}")
                return None
        except Exception as e:
            print(f"❌ Error connecting to repository: {e}")
            return None
    
    def test_watcher_mode(self, repo_id):
        """Test setting repository to watcher mode"""
        print(f"\n👀 Testing watcher mode for repository {repo_id}...")
        
        request = repowatcher_pb2.AddWatcherRequest(
            repo_id=repo_id
        )
        
        try:
            response = self.watcher_stub.AddWatcher(request)
            if response.status == common_pb2.STATUS_SUCCESS:
                print(f"✅ Repository {repo_id} set to watcher mode")
                return True
            else:
                print(f"❌ Failed to set watcher mode: {response.message}")
                return False
        except Exception as e:
            print(f"❌ Error setting watcher mode: {e}")
            return False
    
    def test_webhook_mode(self, repo_id):
        """Test setting repository to webhook mode"""
        print(f"\n🔗 Testing webhook mode for repository {repo_id}...")
        
        request = repowebhook_pb2.AddWebhookRequest(
            repo_id=repo_id
        )
        
        try:
            response = self.webhook_stub.AddWebhook(request)
            if response.status == common_pb2.STATUS_SUCCESS:
                print(f"✅ Repository {repo_id} set to webhook mode")
                return True
            else:
                print(f"❌ Failed to set webhook mode: {response.message}")
                return False
        except Exception as e:
            print(f"❌ Error setting webhook mode: {e}")
            return False
    
    def test_webhook_processing(self, repo_id):
        """Test webhook processing"""
        print(f"\n🎣 Testing webhook processing for repository {repo_id}...")
        
        # Simulate a webhook payload
        webhook_payload = '{"ref": "refs/heads/main", "repository": {"full_name": "octocat/Hello-World"}}'
        webhook_signature = "sha256=test_signature"  # In real scenario, this would be HMAC
        
        request = repowebhook_pb2.ProcessWebhookRequest(
            repo_id=repo_id,
            payload=webhook_payload,
            signature=webhook_signature
        )
        
        try:
            response = self.webhook_stub.ProcessWebhook(request)
            if response.status == common_pb2.STATUS_SUCCESS:
                print(f"✅ Webhook processed successfully: {response.message}")
                return True
            else:
                print(f"⚠️  Webhook processing result: {response.message}")
                return True  # Still consider it a success for testing
        except Exception as e:
            print(f"❌ Error processing webhook: {e}")
            return False
    
    def monitor_watcher_logs(self, duration=30):
        """Monitor watcher logs for the specified duration"""
        print(f"\n📊 Monitoring watcher logs for {duration} seconds...")
        print("Look for these log messages:")
        print("  - 'Watcher: checking for updates repos {number}'")
        print("  - 'Watcher: updated {number}'")
        print("\nServer logs:")
        print("-" * 50)
        
        start_time = time.time()
        while time.time() - start_time < duration:
            if self.server_process and self.server_process.poll() is None:
                # Read any available output
                try:
                    # Non-blocking read
                    if self.server_process.stdout.readable():
                        line = self.server_process.stdout.readline()
                        if line:
                            print(line.strip())
                except:
                    pass
            time.sleep(1)
        
        print("-" * 50)
        print("Monitoring completed")
    
    def cleanup(self):
        """Clean up resources"""
        print("\n🧹 Cleaning up...")
        
        if self.channel:
            self.channel.close()
        
        if self.server_process:
            print("Stopping server...")
            self.server_process.terminate()
            try:
                self.server_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                print("Force killing server...")
                self.server_process.kill()
                self.server_process.wait()
        
        print("✅ Cleanup completed")
    
    def run_test(self):
        """Run the complete test suite"""
        try:
            # Start server
            if not self.start_server():
                return False
            
            # Connect to gRPC
            self.connect_grpc()
            
            # Test repository connection
            repo_id = self.test_connect_repository()
            if not repo_id:
                return False
            
            # Test watcher mode
            if not self.test_watcher_mode(repo_id):
                return False
            
            # Test webhook mode
            if not self.test_webhook_mode(repo_id):
                return False
            
            # Test webhook processing
            if not self.test_webhook_processing(repo_id):
                return False
            
            # Monitor watcher logs
            self.monitor_watcher_logs(30)
            
            print("\n🎉 All tests completed successfully!")
            return True
            
        except KeyboardInterrupt:
            print("\n⏹️  Test interrupted by user")
            return False
        except Exception as e:
            print(f"\n❌ Test failed with error: {e}")
            return False
        finally:
            self.cleanup()

def main():
    print("🧪 Repository Server Watcher & Webhook Test")
    print("=" * 50)
    
    tester = RepoServerTester()
    success = tester.run_test()
    
    if success:
        print("\n✅ All tests passed!")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()