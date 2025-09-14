#!/usr/bin/env python3
"""
Comprehensive test client for the gRPC Repo Server
"""

import grpc
import sys
import os
import argparse

# Add parent directory to path to find generated modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generated import (
    repoconnect_pb2,
    repoconnect_pb2_grpc,
    repodelete_pb2,
    repodelete_pb2_grpc,
    repofetch_pb2,
    repofetch_pb2_grpc,
    reporeader_pb2,
    reporeader_pb2_grpc,
    common_pb2
)

class RepoServerTester:
    def __init__(self, host='localhost', port=50051):
        self.channel = grpc.insecure_channel(f'{host}:{port}')
        self.connect_stub = repoconnect_pb2_grpc.RepoConnectServiceStub(self.channel)
        self.delete_stub = repodelete_pb2_grpc.RepoDeleteServiceStub(self.channel)
        self.fetch_stub = repofetch_pb2_grpc.RepoFetchServiceStub(self.channel)
        self.reader_stub = reporeader_pb2_grpc.RepoReaderServiceStub(self.channel)
    
    def test_connect(self, repo_url, branch="main"):
        """Test connecting to a repository"""
        print(f"🔗 Testing Connect: {repo_url} (branch: {branch})")
        
        request = repoconnect_pb2.RepoConnectRequest(
            repo_url=repo_url,
            branch=branch,
            type=common_pb2.PUBLIC
        )
        
        try:
            response = self.connect_stub.Connect(request)
            print(f"   Status: {response.status}")
            print(f"   Message: {response.message}")
            if response.repo_info:
                print(f"   Repo ID: {response.repo_info.repoid}")
                print(f"   Local Path: {response.repo_info.local_path}")
                return response.repo_info.repoid
            return None
        except grpc.RpcError as e:
            print(f"   ❌ Error: {e.details()}")
            return None
    
    def test_delete(self, repo_id):
        """Test deleting a repository"""
        print(f"🗑️  Testing Delete: {repo_id}")
        
        request = repodelete_pb2.RepoDeleteRequest(repoId=repo_id)
        
        try:
            response = self.delete_stub.Delete(request)
            print(f"   Status: {response.status}")
            print(f"   Message: {response.message}")
            return response.status == common_pb2.STATUS_SUCCESS
        except grpc.RpcError as e:
            print(f"   ❌ Error: {e.details()}")
            return False
    
    def test_fetch(self, repo_id):
        """Test fetching repository info"""
        print(f"📥 Testing Fetch: {repo_id}")
        
        request = repofetch_pb2.RepoFetchRequest(repoId=repo_id)
        
        try:
            response = self.fetch_stub.Fetch(request)
            print(f"   Status: {response.status}")
            print(f"   Message: {response.message}")
            if response.info:
                print(f"   Repo URL: {response.info.repo_url}")
            return response.status == common_pb2.STATUS_SUCCESS
        except grpc.RpcError as e:
            print(f"   ❌ Error: {e.details()}")
            return False
    
    def test_read_file(self, repo_id, file_path):
        """Test reading a file from repository"""
        print(f"📄 Testing Read File: {file_path} in {repo_id}")
        
        request = reporeader_pb2.RepoReaderRequest(
            repoid=repo_id,
            filepath=file_path
        )
        
        try:
            response = self.reader_stub.Read(request)
            print(f"   Status: {response.status}")
            print(f"   Message: {response.message}")
            
            if response.status == common_pb2.STATUS_SUCCESS:
                if response.HasField('file'):
                    print(f"   File: {request.filepath}")
                    print(f"   Content length: {len(response.file.content)} chars")
                    print(f"   Content preview: {response.file.content[:100]}...")
                elif response.HasField('dir'):
                    print(f"   Directory: {response.dir.path}")
                    print(f"   Directory contents: {response.dir.content}")
            
            return response.status == common_pb2.STATUS_SUCCESS
        except grpc.RpcError as e:
            print(f"   ❌ Error: {e.details()}")
            return False
    
    def run_comprehensive_test(self, test_repo_url):
        """Run a comprehensive test suite"""
        print("=" * 60)
        print("🚀 STARTING COMPREHENSIVE TEST SUITE")
        print("=" * 60)
        
        # Test 1: Connect to repository
        repo_id = self.test_connect(test_repo_url)
        if not repo_id:
            print("❌ Connect test failed - aborting")
            return False
        
        print("\n" + "-" * 40)
        
        # Test 2: Fetch repository info
        fetch_success = self.test_fetch(repo_id)
        
        print("\n" + "-" * 40)
        
        # Test 3: Read some files (common files in repos)
        read_success = True
        for test_file in ['README', 'README.md', 'requirements.txt', 'setup.py', 'src/']:
            if self.test_read_file(repo_id, test_file):
                print(f"   ✅ Found: {test_file}")
            else:
                print(f"   ⚠️  Missing: {test_file}")
                read_success = False
            print()
        
        print("-" * 40)
        
        # Test 4: Delete repository
        delete_success = self.test_delete(repo_id)
        
        print("\n" + "=" * 60)
        print("📊 TEST RESULTS SUMMARY")
        print("=" * 60)
        print(f"Connect: {'✅' if repo_id else '❌'}")
        print(f"Fetch: {'✅' if fetch_success else '❌'}")
        print(f"Read: {'✅' if read_success else '⚠️ '}")
        print(f"Delete: {'✅' if delete_success else '❌'}")
        
        overall_success = all([repo_id, fetch_success, delete_success])
        print(f"\nOverall: {'✅ SUCCESS' if overall_success else '❌ FAILED'}")
        
        return overall_success

def main():
    parser = argparse.ArgumentParser(description='Test gRPC Repo Server')
    parser.add_argument('--host', default='localhost', help='Server host')
    parser.add_argument('--port', type=int, default=50051, help='Server port')
    parser.add_argument('--repo', default='https://github.com/octocat/Hello-World.git', 
                       help='Test repository URL')
    parser.add_argument('--test', choices=['connect', 'delete', 'fetch', 'read', 'all'], 
                       default='all', help='Test to run')
    
    args = parser.parse_args()
    
    tester = RepoServerTester(args.host, args.port)
    
    if args.test == 'all':
        tester.run_comprehensive_test(args.repo)
    elif args.test == 'connect':
        tester.test_connect(args.repo)
    elif args.test == 'delete':
        # For delete test, you need to provide a repo_id
        if len(sys.argv) < 4:
            print("Usage for delete test: python test_client.py --test delete <repo_id>")
            return
        repo_id = sys.argv[3]
        tester.test_delete(repo_id)
    elif args.test == 'fetch':
        if len(sys.argv) < 4:
            print("Usage for fetch test: python test_client.py --test fetch <repo_id>")
            return
        repo_id = sys.argv[3]
        tester.test_fetch(repo_id)
    elif args.test == 'read':
        if len(sys.argv) < 5:
            print("Usage for read test: python test_client.py --test read <repo_id> <file_path>")
            return
        repo_id = sys.argv[3]
        file_path = sys.argv[4]
        tester.test_read_file(repo_id, file_path)

if __name__ == '__main__':
    main()