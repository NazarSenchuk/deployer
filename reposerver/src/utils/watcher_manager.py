#!/usr/bin/env python3

"""
Simple Watcher Manager for periodic repository checks
"""

import time
import threading
import logging
import os
from typing import Optional
from config.settings import Settings
from utils.git_utils import GitManager
from utils.db_utils import DatabaseManager

logger = logging.getLogger(__name__)

class WatcherManager:
    """Simple watcher manager that checks repositories periodically"""
    
    def __init__(self, settings: Settings, git_manager: GitManager, db_manager: DatabaseManager):
        self.settings = settings
        self.git_manager = git_manager
        self.db_manager = db_manager
        self.is_running = False
        self.watcher_thread = None
        self.stop_event = threading.Event()
    
    def start(self):
        """Start the watcher manager"""
        if self.is_running:
            logger.warning("Watcher manager is already running")
            return
        
        if not self.settings.watcher.enabled:
            logger.info("Watcher is disabled in configuration")
            return
        
        self.is_running = True
        self.stop_event.clear()
        self.watcher_thread = threading.Thread(target=self._watcher_loop, daemon=True)
        self.watcher_thread.start()
        logger.info(f"Watcher manager started (checking every {self.settings.watcher.period} seconds)")
    
    def stop(self):
        """Stop the watcher manager"""
        if not self.is_running:
            return
        
        self.is_running = False
        self.stop_event.set()
        
        if self.watcher_thread and self.watcher_thread.is_alive():
            self.watcher_thread.join(timeout=5)
        
        logger.info("Watcher manager stopped")
    
    def _watcher_loop(self):
        """Main watcher loop"""
        while not self.stop_event.is_set():
            try:
                # Get all repositories in watcher mode
                watcher_repos = self.db_manager.get_repositories_by_watch_mode("watcher")
                
                if watcher_repos:
                    logger.info(f"Watcher: checking for updates repos {len(watcher_repos)}")
                    
                    updated_count = 0
                    checked_count = 0
                    
                    # Check each repository
                    for repo in watcher_repos:
                        if self.stop_event.is_set():
                            break
                        
                        try:
                            checked_count += 1
                            if self._check_repository(repo):
                                updated_count += 1
                        except Exception as e:
                            logger.error(f"Error checking repository {repo.repo_id}: {e}")
                    
                    # Log results
                    if updated_count > 0:
                        logger.info(f"Watcher: updated {updated_count} repos")
                    else:
                        logger.info(f"Watcher: checked {checked_count} repos, no updates")
                else:
                    logger.debug("No repositories in watcher mode")
                
                # Wait for next check
                self.stop_event.wait(self.settings.watcher.period)
                
            except Exception as e:
                logger.error(f"Error in watcher loop: {e}")
                # Wait a bit before retrying
                self.stop_event.wait(60)
    
    def _check_repository(self, repo):
        """Check a single repository for updates"""
        try:
            logger.debug(f"Checking repository {repo.repo_id} at {repo.local_path}")
            
            # Check if repository directory exists
            if not os.path.exists(repo.local_path):
                logger.warning(f"Repository directory not found: {repo.local_path}")
                return False
            
            # Fetch updates
            has_updates, latest_commit = self.git_manager.fetch_repository(repo.local_path, ssh_key=None)
            
            if has_updates:
                logger.info(f"Repository {repo.repo_id[:8]}... has updates: {latest_commit[:8]}...")
                
                # Get repository info
                repo_info = self.git_manager.get_repo_info(repo.local_path)
                
                # Update database
                self.db_manager.update_repository_commit(
                    repo.repo_id, 
                    latest_commit, 
                    repo_info
                )
                
                logger.info(f"Updated repository {repo.repo_id[:8]}... to commit {latest_commit[:8]}...")
                return True
            else:
                return False
                
        except Exception as e:
            logger.error(f"Error checking repository {repo.repo_id}: {e}")
            return False

# Global watcher manager instance
_watcher_manager = None

def get_watcher_manager(settings: Settings, git_manager: GitManager, db_manager: DatabaseManager) -> WatcherManager:
    """Get or create the global watcher manager instance"""
    global _watcher_manager
    if _watcher_manager is None:
        _watcher_manager = WatcherManager(settings, git_manager, db_manager)
    return _watcher_manager
