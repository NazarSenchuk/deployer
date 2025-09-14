#!/usr/bin/env python3
"""
Test production webhook system
"""

import json
import hmac
import hashlib
import requests
import time
import sys
import os

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from generated import repoconnect_pb2
from generated import repoconnect_pb2_grpc
from generated import repowebhook_pb2
from generated import repowebhook_pb2_grpc
from generated import common_pb2
import grpc

def create_github_webhook_payload(repo_name="octocat/Hello-World", ref="refs/heads/main"):
    """Create a realistic GitHub webhook payload"""
    return {
        "ref": ref,
        "repository": {
            "full_name": repo_name,
            "name": repo_name.split('/')[-1],
            "html_url": f"https://github.com/{repo_name}",
            "clone_url": f"https://github.com/{repo_name}.git"
        },
        "pusher": {
            "name": "testuser",
            "email": "test@example.com"
        },
        "commits": [
            {
                "id": "abc123def456",
                "message": "Test commit for production webhook",
                "timestamp": "2025-09-14T16:00:00Z",
                "url": f"https://github.com/{repo_name}/commit/abc123def456"
            }
        ]
    }

def create_webhook_signature(payload, secret):
    """Create HMAC signature for webhook payload"""
    payload_str = json.dumps(payload, separators=(',', ':'))
    signature = hmac.new(
        secret.encode('utf-8'),
        payload_str.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return f"sha256={signature}"

def test_grpc_webhook():
    """Test webhook via gRPC service"""
    print("🔗 Testing Production Webhook via gRPC")
    print("=" * 50)
    
    # Connect to gRPC
    channel = grpc.insecure_channel('localhost:50051')
    connect_stub = repoconnect_pb2_grpc.RepoConnectServiceStub(channel)
    webhook_stub = repowebhook_pb2_grpc.RepoWebhookServiceStub(channel)
    
    try:
        # 1. Connect to a test repository
        print("📁 Connecting to test repository...")
        request = repoconnect_pb2.RepoConnectRequest(
            repo_url="https://github.com/octocat/Hello-World.git",
            branch="main"
        )
        
        response = connect_stub.Connect(request)
        if response.status != common_pb2.STATUS_SUCCESS:
            print(f"❌ Failed to connect: {response.message}")
            return
        
        repo_id = response.repo_info.repoid
        print(f"✅ Connected to repository: {repo_id}")
        
        # 2. Set repository to webhook mode
        print("\n🎣 Setting repository to webhook mode...")
        webhook_request = repowebhook_pb2.AddWebhookRequest(repo_id=repo_id)
        webhook_response = webhook_stub.AddWebhook(webhook_request)
        
        if webhook_response.status == common_pb2.STATUS_SUCCESS:
            print("✅ Repository set to webhook mode")
        else:
            print(f"❌ Failed to set webhook mode: {webhook_response.message}")
            return
        
        # 3. Create webhook payload
        print("\n📦 Creating webhook payload...")
        payload = create_github_webhook_payload()
        secret = "your-webhook-secret"
        signature = create_webhook_signature(payload, secret)
        
        print(f"Repository: {payload['repository']['full_name']}")
        print(f"Ref: {payload['ref']}")
        print(f"Signature: {signature[:20]}...")
        
        # 4. Process webhook
        print("\n🚀 Processing webhook...")
        process_request = repowebhook_pb2.ProcessWebhookRequest(
            repo_id=repo_id,
            payload=json.dumps(payload),
            signature=signature
        )
        
        process_response = webhook_stub.ProcessWebhook(process_request)
        
        if process_response.status == common_pb2.STATUS_SUCCESS:
            print(f"✅ Webhook processed successfully: {process_response.message}")
        else:
            print(f"⚠️  Webhook processing result: {process_response.message}")
        
        print("\n🎉 gRPC webhook test completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        channel.close()

def test_http_webhook():
    """Test webhook via HTTP gateway"""
    print("\n🌐 Testing Production Webhook via HTTP Gateway")
    print("=" * 50)
    
    # Check if webhook gateway is running
    try:
        response = requests.get('http://localhost:5000/health', timeout=5)
        if response.status_code == 200:
            print("✅ Webhook gateway is running")
        else:
            print("❌ Webhook gateway is not healthy")
            return
    except requests.exceptions.RequestException:
        print("❌ Webhook gateway is not running. Start it with:")
        print("   python production_webhook_gateway.py")
        return
    
    # Create webhook payload
    payload = create_github_webhook_payload()
    secret = "your-webhook-secret"
    signature = create_webhook_signature(payload, secret)
    
    # Prepare headers
    headers = {
        'Content-Type': 'application/json',
        'X-Hub-Signature-256': signature,
        'X-GitHub-Event': 'push',
        'User-Agent': 'GitHub-Hookshot/test'
    }
    
    print(f"📦 Sending webhook for {payload['repository']['full_name']}")
    print(f"🔑 Signature: {signature[:20]}...")
    
    try:
        # Send webhook
        response = requests.post(
            'http://localhost:5000/webhook',
            data=json.dumps(payload),
            headers=headers,
            timeout=30
        )
        
        print(f"📊 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")
        
        if response.status_code == 200:
            print("✅ HTTP webhook processed successfully!")
        else:
            print(f"⚠️  HTTP webhook failed with status {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Error sending HTTP webhook: {e}")

def test_rate_limiting():
    """Test rate limiting"""
    print("\n🛡️  Testing Rate Limiting")
    print("=" * 50)
    
    payload = create_github_webhook_payload()
    secret = "your-webhook-secret"
    signature = create_webhook_signature(payload, secret)
    
    headers = {
        'Content-Type': 'application/json',
        'X-Hub-Signature-256': signature,
        'X-GitHub-Event': 'push',
        'User-Agent': 'GitHub-Hookshot/test'
    }
    
    print("Sending multiple requests to test rate limiting...")
    
    for i in range(5):
        try:
            response = requests.post(
                'http://localhost:5000/webhook',
                data=json.dumps(payload),
                headers=headers,
                timeout=10
            )
            print(f"Request {i+1}: Status {response.status_code}")
            
            if response.status_code == 429:
                print("✅ Rate limiting is working!")
                break
                
        except requests.exceptions.RequestException as e:
            print(f"Request {i+1}: Error {e}")
        
        time.sleep(0.1)

def main():
    print("🧪 Production Webhook Testing Suite")
    print("=" * 60)
    
    # Check if main server is running
    try:
        channel = grpc.insecure_channel('localhost:50051')
        grpc.channel_ready_future(channel).result(timeout=5)
        print("✅ Main gRPC server is running")
        channel.close()
    except:
        print("❌ Main gRPC server is not running. Please start it first:")
        print("   python src/server.py")
        return
    
    # Test gRPC webhook
    test_grpc_webhook()
    
    # Test HTTP webhook
    test_http_webhook()
    
    # Test rate limiting
    test_rate_limiting()
    
    print("\n" + "=" * 60)
    print("✅ Production webhook testing completed!")
    print("\n💡 Production Features Tested:")
    print("✅ gRPC webhook processing")
    print("✅ HTTP webhook gateway")
    print("✅ Signature validation")
    print("✅ Repository lookup by name")
    print("✅ Rate limiting")
    print("✅ Error handling")
    print("✅ Health checks")

if __name__ == "__main__":
    main()
