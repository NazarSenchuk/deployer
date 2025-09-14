#!/usr/bin/env python3

import grpc
import uuid
import time
import threading
import logging
from typing import Optional, Dict, Set
from datetime import datetime, timedelta
from generated import repowatcher_pb2
from generated import repowatcher_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from utils.git_utils import GitManager

logger = logging.getLogger(__name__)

class WatcherService(BaseService, repowatcher_pb2_grpc.RepoWatcherServiceServicer):
    """Service for monitoring repository changes with periodic checks"""
    
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
        self.git_manager = git_manager or GitManager()
        self.watchers: Dict[str, Dict] = {}  # watcher_id -> watcher_info
        self.active_watchers: Set[str] = set()  # Set of active watcher IDs
        self.watcher_threads: Dict[str, threading.Thread] = {}  # watcher_id -> thread
        self.stop_event = threading.Event()
        self._start_watcher_manager()
    
    def _start_watcher_manager(self):
        """Start the background watcher manager thread"""
        manager_thread = threading.Thread(target=self._watcher_manager_loop, daemon=True)
        manager_thread.start()
        logger.info("Watcher manager started")
    
    def _watcher_manager_loop(self):
        """Main loop for managing all watchers"""
        while not self.stop_event.is_set():
            try:
                current_time = time.time()
                
                for watcher_id, watcher_info in self.watchers.items():
                    if not watcher_info.get('is_active', False):
                        continue
                    
                    last_check = watcher_info.get('last_check', 0)
                    check_interval = watcher_info.get('check_interval', 300)  # Default 5 minutes
                    
                    if current_time - last_check >= check_interval:
                        # Start a new check for this watcher
                        if watcher_id not in self.watcher_threads or not self.watcher_threads[watcher_id].is_alive():
                            self._start_watcher_check(watcher_id)
                
                # Sleep for a short interval before next check
                time.sleep(10)  # Check every 10 seconds
                
            except Exception as e:
                logger.error(f"Error in watcher manager loop: {e}")
                time.sleep(30)  # Wait longer on error
    
    def _start_watcher_check(self, watcher_id: str):
        """Start a background check for a specific watcher"""
        def check_repo():
            try:
                watcher_info = self.watchers.get(watcher_id)
                if not watcher_info:
                    return
                
                repo_id = watcher_info['repo_id']
                repo = self.db_manager.get_repository(repo_id)
                
                if not repo:
                    logger.warning(f"Repository {repo_id} not found for watcher {watcher_id}")
                    return
                
                # Check for updates
                has_updates, latest_commit = self.git_manager.fetch_repository(repo.local_path)
                
                if has_updates:
                    logger.info(f"Repository {repo_id} has updates, latest commit: {latest_commit}")
                    
                    # Update repository info
                    repo_info = self.git_manager.get_repo_info(repo.local_path)
                    
                    # Update database
                    self.db_manager.update_repository_commit(repo_id, latest_commit, repo_info)
                    
                    # Notify subscribers (if any)
                    self._notify_subscribers(repo_id, latest_commit, repo_info)
                
                # Update last check time
                self.watchers[watcher_id]['last_check'] = time.time()
                
            except Exception as e:
                logger.error(f"Error checking repository for watcher {watcher_id}: {e}")
        
        thread = threading.Thread(target=check_repo, daemon=True)
        self.watcher_threads[watcher_id] = thread
        thread.start()
    
    def _notify_subscribers(self, repo_id: str, commit_hash: str, repo_info: Dict):
        """Notify subscribers about repository changes"""
        # This would be implemented with a proper pub/sub system
        # For now, we'll just log the change
        logger.info(f"Repository {repo_id} updated: {commit_hash}")
    
    def AddWatcher(self, request, context):
        """Add a repository to periodic watching"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowatcher_pb2.AddWatcherResponse(
                    repo_id="",
                    watcher_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Check if repository exists
            repo = self.db_manager.get_repository(request.repo_id)
            if not repo:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository not found")
                return repowatcher_pb2.AddWatcherResponse(
                    repo_id=request.repo_id,
                    watcher_id="",
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Repository not found"
                )
            
            # Generate watcher ID
            watcher_id = str(uuid.uuid4())
            
            # Create watcher configuration
            watcher_info = {
                'watcher_id': watcher_id,
                'repo_id': request.repo_id,
                'check_interval': request.check_interval or 300,  # Default 5 minutes
                'auto_fetch': request.auto_fetch if request.HasField('auto_fetch') else True,
                'is_active': True,
                'last_check': 0,
                'created_at': time.time()
            }
            
            # Store watcher
            self.watchers[watcher_id] = watcher_info
            self.active_watchers.add(watcher_id)
            
            logger.info(f"Added watcher {watcher_id} for repository {request.repo_id}")
            
            return repowatcher_pb2.AddWatcherResponse(
                repo_id=request.repo_id,
                watcher_id=watcher_id,
                status=common_pb2.STATUS_SUCCESS,
                message=f"Watcher added successfully"
            )
            
        except Exception as e:
            logger.error(f"Error adding watcher: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowatcher_pb2.AddWatcherResponse(
                repo_id=request.repo_id if request.repo_id else "",
                watcher_id="",
                status=common_pb2.STATUS_ERROR,
                message=f"Error adding watcher: {str(e)}"
            )
    
    def RemoveWatcher(self, request, context):
        """Remove a repository from periodic watching"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowatcher_pb2.RemoveWatcherResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Find watcher by repo_id
            watcher_id = None
            for wid, winfo in self.watchers.items():
                if winfo['repo_id'] == request.repo_id:
                    watcher_id = wid
                    break
            
            if not watcher_id:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Watcher not found")
                return repowatcher_pb2.RemoveWatcherResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Watcher not found"
                )
            
            # Deactivate watcher
            if watcher_id in self.watchers:
                self.watchers[watcher_id]['is_active'] = False
                self.active_watchers.discard(watcher_id)
            
            # Stop watcher thread if running
            if watcher_id in self.watcher_threads:
                thread = self.watcher_threads[watcher_id]
                if thread.is_alive():
                    # Note: We can't forcefully stop the thread, but it will stop on next check
                    pass
                del self.watcher_threads[watcher_id]
            
            logger.info(f"Removed watcher {watcher_id} for repository {request.repo_id}")
            
            return repowatcher_pb2.RemoveWatcherResponse(
            repo_id=request.repo_id,
            status=common_pb2.STATUS_SUCCESS,
                message="Watcher removed successfully"
            )
            
        except Exception as e:
            logger.error(f"Error removing watcher: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowatcher_pb2.RemoveWatcherResponse(
                repo_id=request.repo_id if request.repo_id else "",
                status=common_pb2.STATUS_ERROR,
                message=f"Error removing watcher: {str(e)}"
            )
    
    def WatchRepo(self, request, context):
        """Stream repository changes to client"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return
            
            # Check if repository exists
            repo = self.db_manager.get_repository(request.repo_id)
            if not repo:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository not found")
                return
            
            # This is a simplified implementation
            # In a real system, you'd use a proper pub/sub mechanism
            # For now, we'll just send periodic status updates
            
            last_commit = repo.last_commit
            check_count = 0
            
            while not context.cancelled():
                try:
                    # Check for updates
                    has_updates, latest_commit = self.git_manager.fetch_repository(repo.local_path)
                    
                    if has_updates and latest_commit != last_commit:
                        # Get commit info
                        repo_info = self.git_manager.get_repo_info(repo.local_path)
                        
                        # Send update to client
                        response = repowatcher_pb2.WatchResponse(
                            repo_id=request.repo_id,
                            commit_hash=latest_commit,
                            author=repo_info.get('commit_info', {}).get('author', 'Unknown'),
                            message=repo_info.get('commit_info', {}).get('message', 'No message'),
                            timestamp=int(time.time()),
                            event_type="new_commit"
                        )
                        
                        yield response
                        last_commit = latest_commit
                    
                    # Wait before next check
                    time.sleep(30)  # Check every 30 seconds
                    check_count += 1
                    
                    # Send periodic heartbeat
                    if check_count % 10 == 0:  # Every 5 minutes
                        response = repowatcher_pb2.WatchResponse(
            repo_id=request.repo_id,
                            commit_hash=last_commit,
                            author="System",
                            message="Heartbeat",
                            timestamp=int(time.time()),
                            event_type="heartbeat"
                        )
                        yield response
                        
                except Exception as e:
                    logger.error(f"Error in WatchRepo stream: {e}")
                    time.sleep(60)  # Wait longer on error
                    
        except Exception as e:
            logger.error(f"Error in WatchRepo: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
    
    def ListWatchers(self, request, context):
        """List all active watchers"""
        try:
            watcher_infos = []
            
            for watcher_id, watcher_info in self.watchers.items():
                if watcher_info.get('is_active', False):
                    watcher_infos.append(repowatcher_pb2.WatcherInfo(
                        watcher_id=watcher_id,
                        repo_id=watcher_info['repo_id'],
                        check_interval=watcher_info['check_interval'],
                        auto_fetch=watcher_info['auto_fetch'],
                        is_active=watcher_info['is_active'],
                        last_check=int(watcher_info['last_check']),
                        created_at=int(watcher_info['created_at'])
                    ))
            
            return repowatcher_pb2.ListWatchersResponse(
                watchers=watcher_infos,
            status=common_pb2.STATUS_SUCCESS,
                message=f"Found {len(watcher_infos)} active watchers"
            )
            
        except Exception as e:
            logger.error(f"Error listing watchers: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowatcher_pb2.ListWatchersResponse(
                watchers=[],
                status=common_pb2.STATUS_ERROR,
                message=f"Error listing watchers: {str(e)}"
            )
    
    def UpdateWatcher(self, request, context):
        """Update watcher configuration"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowatcher_pb2.UpdateWatcherResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Find watcher by repo_id
            watcher_id = None
            for wid, winfo in self.watchers.items():
                if winfo['repo_id'] == request.repo_id:
                    watcher_id = wid
                    break
            
            if not watcher_id:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Watcher not found")
                return repowatcher_pb2.UpdateWatcherResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Watcher not found"
                )
            
            # Update watcher configuration
            if request.check_interval > 0:
                self.watchers[watcher_id]['check_interval'] = request.check_interval
            
            if request.HasField('auto_fetch'):
                self.watchers[watcher_id]['auto_fetch'] = request.auto_fetch
            
            logger.info(f"Updated watcher {watcher_id} for repository {request.repo_id}")
            
            return repowatcher_pb2.UpdateWatcherResponse(
            repo_id=request.repo_id,
            status=common_pb2.STATUS_SUCCESS,
                message="Watcher updated successfully"
            )
            
        except Exception as e:
            logger.error(f"Error updating watcher: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowatcher_pb2.UpdateWatcherResponse(
                repo_id=request.repo_id if request.repo_id else "",
                status=common_pb2.STATUS_ERROR,
                message=f"Error updating watcher: {str(e)}"
            )
    
    def stop_all_watchers(self):
        """Stop all watchers (for graceful shutdown)"""
        self.stop_event.set()
        for watcher_id in list(self.active_watchers):
            self.watchers[watcher_id]['is_active'] = False
        self.active_watchers.clear()
        logger.info("All watchers stopped")