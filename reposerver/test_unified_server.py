#!/usr/bin/env python3
"""
Test the unified server functionality
"""

import requests
import time
import subprocess
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_health_endpoint():
    """Test the health endpoint"""
    print("🏥 Testing health endpoint...")
    
    try:
        response = requests.get("http://localhost:5000/health", timeout=5)
        if response.status_code == 200:
            print("✅ Health endpoint working")
            print(f"Response: {response.json()}")
            return True
        else:
            print(f"❌ Health endpoint failed: {response.status_code}")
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
        
        response = requests.post(
            "http://localhost:5000/webhook",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=5
        )
        
        print(f"Webhook response: {response.status_code}")
        if response.status_code in [200, 404]:  # 404 is expected for unknown repo
            print("✅ Webhook endpoint responding")
            return True
        else:
            print(f"❌ Webhook endpoint failed: {response.status_code}")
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
            ["netstat", "-ln", "|", "grep", "50051"],
            shell=True,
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

def main():
    """Run all tests"""
    print("🧪 Testing Unified Repository Server")
    print("=" * 40)
    
    # Wait a moment for server to start
    print("⏳ Waiting for server to start...")
    time.sleep(3)
    
    tests = [
        test_health_endpoint,
        test_webhook_endpoint,
        test_gRPC_server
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
