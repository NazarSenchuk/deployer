#!/usr/bin/env python3
"""
Simple test for the unified server using only built-in libraries
"""

import urllib.request
import urllib.error
import json
import time
import subprocess
import sys
import os

def test_health_endpoint():
    """Test the health endpoint"""
    print("🏥 Testing health endpoint...")
    
    try:
        with urllib.request.urlopen("http://localhost:5000/health", timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode())
                print("✅ Health endpoint working")
                print(f"Response: {data}")
                return True
            else:
                print(f"❌ Health endpoint failed: {response.status}")
                return False
    except Exception as e:
        print(f"❌ Health endpoint error: {e}")
        return False

def test_webhook_endpoint():
    """Test the webhook endpoint"""
    print("🎣 Testing webhook endpoint...")
    
    try:
        # Test with a simple payload
        payload = {
            "repository": {
                "full_name": "test/repo"
            }
        }
        
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            "http://localhost:5000/webhook",
            data=data,
            headers={"Content-Type": "application/json"}
        )
        
        with urllib.request.urlopen(req, timeout=5) as response:
            print(f"Webhook response: {response.status}")
            if response.status in [200, 404]:  # 404 is expected for unknown repo
                print("✅ Webhook endpoint responding")
                return True
            else:
                print(f"❌ Webhook endpoint failed: {response.status}")
                return False
    except Exception as e:
        print(f"❌ Webhook endpoint error: {e}")
        return False

def test_gRPC_server():
    """Test if gRPC server is running"""
    print("📡 Testing gRPC server...")
    
    try:
        # Check if port 50051 is listening
        result = subprocess.run(
            ["netstat", "-ln"],
            capture_output=True,
            text=True
        )
        
        if "50051" in result.stdout:
            print("✅ gRPC server port is listening")
            return True
        else:
            print("❌ gRPC server port not listening")
            return False
    except Exception as e:
        print(f"❌ gRPC server test error: {e}")
        return False

def test_server_process():
    """Test if server process is running"""
    print("🔍 Testing server process...")
    
    try:
        result = subprocess.run(
            ["ps", "aux"],
            capture_output=True,
            text=True
        )
        
        if "unified_server.py" in result.stdout:
            print("✅ Unified server process is running")
            return True
        else:
            print("❌ Unified server process not found")
            return False
    except Exception as e:
        print(f"❌ Process test error: {e}")
        return False

def main():
    """Run all tests"""
    print("🧪 Testing Unified Repository Server")
    print("=" * 40)
    
    # Wait a moment for server to start
    print("⏳ Waiting for server to start...")
    time.sleep(3)
    
    tests = [
        test_server_process,
        test_gRPC_server,
        test_health_endpoint,
        test_webhook_endpoint
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        print()
    
    print(f"📊 Test Results: {passed}/{total} passed")
    
    if passed == total:
        print("🎉 All tests passed! Unified server is working correctly.")
    else:
        print("❌ Some tests failed. Check the server logs.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
