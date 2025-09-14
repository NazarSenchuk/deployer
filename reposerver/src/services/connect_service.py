import grpc
import uuid
import os
from generated import repoconnect_pb2
from generated import repoconnect_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from typing import Optional

class ConnectService(BaseService, repoconnect_pb2_grpc.RepoConnectServiceServicer):
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
    
    def Connect(self, request, context):
        try:
            # Log operation
            self.log_operation("Connect", repo_url=request.repo_url, branch=request.branch)
            
            # Validate request
            if not request.repo_url:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository URL is required")
                return repoconnect_pb2.RepoConnectResponse(
                    status=common_pb2.STATUS_ERROR,
                    message="Repository URL is required"
                )
            
            # Validate repository URL
            if not self.validate_repo_url(request.repo_url):
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Invalid repository URL")
                return repoconnect_pb2.RepoConnectResponse(
                    status=common_pb2.STATUS_ERROR,
                    message="Invalid repository URL"
                )
            
            # Validate branch name if provided
            if request.branch and not self.validate_branch_name(request.branch):
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Invalid branch name")
                return repoconnect_pb2.RepoConnectResponse(
                    status=common_pb2.STATUS_ERROR,
                    message="Invalid branch name"
                )
            
            # Generate unique repo ID
            repo_id = str(uuid.uuid4())
            
            # Clone repository using pygit2
            repo_dir, last_commit = self.git_manager.clone_repository(
                repo_url=request.repo_url,
                branch=request.branch or "main",
                ssh_key=None,  # No SSH key support for now
                repo_id=repo_id
            )
            
            # Get additional repository info
            repo_info = self.git_manager.get_repo_info(repo_dir)
            
            # Save to database
            repo_db = self.db_manager.add_repository(
                repo_id=repo_id,
                repo_url=request.repo_url,
                branch=request.branch or "main",
                repo_type="GIT",
                local_path=repo_dir,
                last_commit=last_commit,
                metadata=repo_info
            )
            
            # Build response
            return repoconnect_pb2.RepoConnectResponse(
                status=common_pb2.STATUS_SUCCESS,
                message=f"Successfully connected to {request.repo_url}",
                repo_info=common_pb2.RepoInfo(
                    repoid=repo_id,
                    repo_url=request.repo_url,
                    branch=request.branch or "main",
                    type=common_pb2.PUBLIC,
                    latest_commit_hash=last_commit,
                    local_path=repo_dir
                )
            )
            
        except Exception as e:
            # Log error using the base service method
            self.log_operation("Connect", error=str(e))
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repoconnect_pb2.RepoConnectResponse(
                status=common_pb2.STATUS_ERROR,
                message=f"Error connecting to repository: {str(e)}"
            )
    
    def validate_repo_url(self, repo_url: str) -> bool:
        """Validate repository URL format"""
        if not repo_url:
            return False
        
        # Basic URL validation
        valid_schemes = ['http', 'https', 'git', 'ssh']
        for scheme in valid_schemes:
            if repo_url.startswith(f"{scheme}://"):
                return True
        
        # Check for SSH format (git@host:path)
        if '@' in repo_url and ':' in repo_url:
            return True
        
        return False
    
    def validate_branch_name(self, branch: str) -> bool:
        """Validate branch name format"""
        if not branch:
            return False
        
        # Basic branch name validation
        invalid_chars = ['..', '~', '^', ':', '?', '*', '[', '\\']
        for char in invalid_chars:
            if char in branch:
                return False
        
        return len(branch) > 0 and len(branch) <= 255