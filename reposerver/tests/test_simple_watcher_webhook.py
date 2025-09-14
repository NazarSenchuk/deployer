#!/usr/bin/env python3

"""
Simple test for Watcher and Webhook functionality
"""

import sys
import os
import time
import json

# Add the src directory to the Python path
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from config.settings import Settings
from utils.git_utils import GitManager
from utils.db_utils import DatabaseManager
from utils.watcher_manager import WatcherManager
from utils.webhook_handler import WebhookHandler

def test_simple_watcher_webhook():
    """Test the simple watcher and webhook functionality"""
    print("Testing Simple Watcher and Webhook...")
    
    # Load settings
    settings = Settings.load("config.yaml")
    print(f"Watcher enabled: {settings.watcher.enabled}")
    print(f"Watcher period: {settings.watcher.period} seconds")
    print(f"Webhook enabled: {settings.webhook.enabled}")
    
    # Create managers
    db_manager = DatabaseManager(settings.database.url)
    git_manager = GitManager(settings.git.base_path)
    
    # Test 1: Add a repository
    print("\n1. Adding test repository...")
    repo_id = "test-repo-123"
    db_manager.add_repository(
        repo_id=repo_id,
        repo_url="https://github.com/octocat/Hello-World.git",
        branch="main",
        repo_type="GIT",
        local_path="/tmp/test_repos/test-repo-123"
    )
    print(f"   Added repository: {repo_id}")
    
    # Test 2: Set repository to watcher mode
    print("\n2. Setting repository to watcher mode...")
    success = db_manager.update_repository_watch_mode(repo_id, "watcher")
    print(f"   Set to watcher mode: {success}")
    
    # Test 3: Check watcher repositories
    print("\n3. Checking watcher repositories...")
    watcher_repos = db_manager.get_repositories_by_watch_mode("watcher")
    print(f"   Found {len(watcher_repos)} repositories in watcher mode")
    for repo in watcher_repos:
        print(f"   - {repo.repo_id}: {repo.watch_mode}")
    
    # Test 4: Set repository to webhook mode
    print("\n4. Setting repository to webhook mode...")
    success = db_manager.update_repository_watch_mode(repo_id, "webhook")
    print(f"   Set to webhook mode: {success}")
    
    # Test 5: Check webhook repositories
    print("\n5. Checking webhook repositories...")
    webhook_repos = db_manager.get_repositories_by_watch_mode("webhook")
    print(f"   Found {len(webhook_repos)} repositories in webhook mode")
    for repo in webhook_repos:
        print(f"   - {repo.repo_id}: {repo.watch_mode}")
    
    # Test 6: Test webhook handler
    print("\n6. Testing webhook handler...")
    webhook_handler = WebhookHandler(settings, git_manager, db_manager)
    
    # Create a mock webhook payload
    webhook_payload = json.dumps({
        "ref": "refs/heads/main",
        "commits": [{
            "id": "abc123",
            "message": "Test commit",
            "author": {"name": "Test User"}
        }]
    })
    
    # Test webhook processing (this will fail because repo doesn't exist locally, but that's expected)
    success = webhook_handler.process_webhook(repo_id, webhook_payload)
    print(f"   Webhook processing result: {success}")
    
    # Test 7: Test watcher manager (just create it, don't start)
    print("\n7. Testing watcher manager...")
    watcher_manager = WatcherManager(settings, git_manager, db_manager)
    print(f"   Watcher manager created: {watcher_manager is not None}")
    print(f"   Watcher enabled: {settings.watcher.enabled}")
    
    print("\n✅ Simple Watcher and Webhook test completed!")
    print("\nHow it works:")
    print("- Watcher mode: Server checks repositories every config.watcher.period seconds")
    print("- Webhook mode: Repository updates only when external webhook is received")
    print("- Repositories can be set to 'none', 'watcher', or 'webhook' mode")

if __name__ == "__main__":
    test_simple_watcher_webhook()
