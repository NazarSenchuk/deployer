import grpc
import os
from generated import repofetch_pb2
from generated import repofetch_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from typing import Optional

class FetchService(BaseService, repofetch_pb2_grpc.RepoFetchServiceServicer):
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
    
    def Fetch(self, request, context):
        try:
            if not request.repoId:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repofetch_pb2.RepoFetchResponse(
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Get repository from database
            repo = self.db_manager.get_repository(request.repoId)
            if not repo:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository not found")
                return repofetch_pb2.RepoFetchResponse(
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Repository not found"
                )
            
            # Check if repository directory exists
            if not os.path.exists(repo.local_path):
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository directory not found")
                return repofetch_pb2.RepoFetchResponse(
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Repository directory not found"
                )
            
            # Fetch updates
            has_updates, latest_commit = self.git_manager.fetch_repository(repo.local_path)
            
            if has_updates:
                # Get repository info
                repo_info = self.git_manager.get_repo_info(repo.local_path)
                
                # Update database
                self.db_manager.update_repository_commit(
                    request.repoId, 
                    latest_commit, 
                    repo_info
                )
                
                self.log_operation("Fetch", repo_id=request.repoId, updated=True, commit=latest_commit)
                
                return repofetch_pb2.RepoFetchResponse(
                    status=common_pb2.STATUS_SUCCESS,
                    message=f"Repository updated to commit {latest_commit}",
                    has_updates=True,
                    latest_commit=latest_commit
                )
            else:
                return repofetch_pb2.RepoFetchResponse(
                    status=common_pb2.STATUS_SUCCESS,
                    message="Repository is already up to date",
                    has_updates=False,
                    latest_commit=repo.last_commit
                )
                
        except Exception as e:
            self.log_operation("Fetch", repo_id=request.repoId, error=str(e))
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repofetch_pb2.RepoFetchResponse(
                status=common_pb2.STATUS_ERROR,
                message=f"Error fetching repository: {str(e)}"
            )