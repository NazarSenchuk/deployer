#!/usr/bin/env python3

"""
Simple Watcher Service - just sets repository watch mode
"""

import grpc
import logging
from generated import repowatcher_pb2
from generated import repowatcher_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from typing import Optional

logger = logging.getLogger(__name__)

class SimpleWatcherService(BaseService, repowatcher_pb2_grpc.RepoWatcherServiceServicer):
    """Simple watcher service that just sets repository watch mode"""
    
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
    
    def AddWatcher(self, request, context):
        """Set repository to watcher mode"""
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
            
            # Set repository to watcher mode
            success = self.db_manager.update_repository_watch_mode(request.repo_id, "watcher")
            
            if success:
                logger.info(f"Set repository {request.repo_id} to watcher mode")
                return repowatcher_pb2.AddWatcherResponse(
                    repo_id=request.repo_id,
                    watcher_id=request.repo_id,  # Use repo_id as watcher_id for simplicity
                    status=common_pb2.STATUS_SUCCESS,
                    message="Repository set to watcher mode"
                )
            else:
                return repowatcher_pb2.AddWatcherResponse(
                    repo_id=request.repo_id,
                    watcher_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Failed to set watcher mode"
                )
            
        except Exception as e:
            logger.error(f"Error setting watcher mode: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowatcher_pb2.AddWatcherResponse(
                repo_id=request.repo_id if request.repo_id else "",
                watcher_id="",
                status=common_pb2.STATUS_ERROR,
                message=f"Error setting watcher mode: {str(e)}"
            )
    
    def RemoveWatcher(self, request, context):
        """Remove repository from watcher mode"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowatcher_pb2.RemoveWatcherResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Set repository to none mode
            success = self.db_manager.update_repository_watch_mode(request.repo_id, "none")
            
            if success:
                logger.info(f"Removed repository {request.repo_id} from watcher mode")
                return repowatcher_pb2.RemoveWatcherResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_SUCCESS,
                    message="Repository removed from watcher mode"
                )
            else:
                return repowatcher_pb2.RemoveWatcherResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_ERROR,
                    message="Failed to remove watcher mode"
                )
            
        except Exception as e:
            logger.error(f"Error removing watcher mode: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowatcher_pb2.RemoveWatcherResponse(
                repo_id=request.repo_id if request.repo_id else "",
                status=common_pb2.STATUS_ERROR,
                message=f"Error removing watcher mode: {str(e)}"
            )
    
    def WatchRepo(self, request, context):
        """Stream repository changes (simplified - just return current status)"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return
            
            # Get repository
            repo = self.db_manager.get_repository(request.repo_id)
            if not repo:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository not found")
                return
            
            # Send current status
            yield repowatcher_pb2.WatchResponse(
                repo_id=request.repo_id,
                commit_hash=repo.last_commit or "unknown",
                author="System",
                message="Repository is in watcher mode",
                timestamp=0,
                event_type="status"
            )
            
        except Exception as e:
            logger.error(f"Error in WatchRepo: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
    
    def ListWatchers(self, request, context):
        """List repositories in watcher mode"""
        try:
            watcher_repos = self.db_manager.get_repositories_by_watch_mode("watcher")
            
            watcher_infos = []
            for repo in watcher_repos:
                watcher_infos.append(repowatcher_pb2.WatcherInfo(
                    watcher_id=repo.repo_id,
                    repo_id=repo.repo_id,
                    check_interval=self.settings.watcher.period,
                    auto_fetch=True,
                    is_active=repo.is_active,
                    last_check=0,
                    created_at=int(repo.created_at.timestamp())
                ))
            
            return repowatcher_pb2.ListWatchersResponse(
                watchers=watcher_infos,
                status=common_pb2.STATUS_SUCCESS,
                message=f"Found {len(watcher_infos)} repositories in watcher mode"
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
        """Update watcher (simplified - just confirm it's in watcher mode)"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowatcher_pb2.UpdateWatcherResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Check if repository is in watcher mode
            repo = self.db_manager.get_repository(request.repo_id)
            if not repo or repo.watch_mode != "watcher":
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository not in watcher mode")
                return repowatcher_pb2.UpdateWatcherResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Repository not in watcher mode"
                )
            
            return repowatcher_pb2.UpdateWatcherResponse(
                repo_id=request.repo_id,
                status=common_pb2.STATUS_SUCCESS,
                message="Watcher mode confirmed"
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
