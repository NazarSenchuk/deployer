#!/usr/bin/env python3
"""
Simple webhook testing without external packages
Uses only built-in Python libraries and gRPC
"""

import json
import hmac
import hashlib
import grpc
import sys
import os
import time

# Add the src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from generated import repoconnect_pb2
from generated import repoconnect_pb2_grpc
from generated import repowebhook_pb2
from generated import repowebhook_pb2_grpc
from generated import common_pb2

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
                "message": "Test commit for webhook",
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

def test_webhook_processing():
    """Test webhook processing via gRPC"""
    print("🎣 Testing Webhook Processing")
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
        secret = "your-webhook-secret"  # From config.yaml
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
        
        print("\n🎉 Webhook test completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        channel.close()

def test_webhook_with_different_repos():
    """Test webhook with different repository scenarios"""
    print("\n🔄 Testing Different Webhook Scenarios")
    print("=" * 50)
    
    channel = grpc.insecure_channel('localhost:50051')
    webhook_stub = repowebhook_pb2_grpc.RepoWebhookServiceStub(channel)
    
    try:
        # Test scenarios
        test_cases = [
            {
                "name": "Main branch push",
                "payload": create_github_webhook_payload("octocat/Hello-World", "refs/heads/main")
            },
            {
                "name": "Feature branch push", 
                "payload": create_github_webhook_payload("octocat/Hello-World", "refs/heads/feature/new-feature")
            },
            {
                "name": "Tag push",
                "payload": create_github_webhook_payload("octocat/Hello-World", "refs/tags/v1.0.0")
            }
        ]
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"\n{i}. Testing: {test_case['name']}")
            
            # Create signature
            secret = "your-webhook-secret"
            signature = create_webhook_signature(test_case['payload'], secret)
            
            # Process webhook
            process_request = repowebhook_pb2.ProcessWebhookRequest(
                repo_id="test-repo-id",  # This will fail but we can see the validation
                payload=json.dumps(test_case['payload']),
                signature=signature
            )
            
            process_response = webhook_stub.ProcessWebhook(process_request)
            print(f"   Result: {process_response.message}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        channel.close()

def show_github_webhook_setup():
    """Show how to set up GitHub webhooks"""
    print("\n📋 GitHub Webhook Setup Guide")
    print("=" * 50)
    print("To test with real GitHub webhooks:")
    print()
    print("1. 🌐 Expose your server to the internet:")
    print("   - Use ngrok: ngrok http 50051")
    print("   - Or deploy to a cloud service")
    print()
    print("2. 🔧 Add webhook to GitHub repository:")
    print("   - Go to repository Settings > Webhooks")
    print("   - Click 'Add webhook'")
    print("   - Set Payload URL: https://your-domain.com/webhook")
    print("   - Set Content type: application/json")
    print("   - Set Secret: your-webhook-secret")
    print("   - Select events: Just the push event")
    print()
    print("3. 🧪 Test the webhook:")
    print("   - Push a commit to the repository")
    print("   - Check your server logs for webhook processing")
    print()
    print("4. 🔍 Monitor webhook delivery:")
    print("   - GitHub shows webhook delivery status")
    print("   - Check your server logs for processing results")

def main():
    print("🧪 Simple Webhook Testing Suite")
    print("=" * 60)
    
    # Check if server is running
    try:
        channel = grpc.insecure_channel('localhost:50051')
        grpc.channel_ready_future(channel).result(timeout=5)
        print("✅ Server is running")
        channel.close()
    except:
        print("❌ Server is not running. Please start the server first:")
        print("   python src/server.py")
        return
    
    # Test webhook processing
    test_webhook_processing()
    
    # Test different scenarios
    test_webhook_with_different_repos()
    
    # Show setup guide
    show_github_webhook_setup()
    
    print("\n" + "=" * 60)
    print("✅ Webhook testing completed!")
    print("💡 No external packages needed - uses only built-in Python libraries")

if __name__ == "__main__":
    main()
