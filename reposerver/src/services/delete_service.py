import grpc
import logging
from typing import Optional
from generated import repodelete_pb2
from generated import repodelete_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings

logger = logging.getLogger(__name__)

class DeleteService(BaseService, repodelete_pb2_grpc.RepoDeleteServiceServicer):
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
    
    def _cleanup_repository(self, repo_id: str, local_path: str) -> bool:
        """
        Comprehensive cleanup of repository resources using existing GitManager methods
        """
        success = True
        
        # 1. Remove local files using the existing git_utils method
        if local_path:
            try:
                self.git_manager.cleanup_repository(local_path)
                logger.info(f"Successfully cleaned up local files for repo {repo_id}")
            except Exception as e:
                success = False
                logger.error(f"Failed to remove local files for repo {repo_id}: {e}")
        
        # 2. Remove from database
        try:
            db_success = self.db_manager.delete_repository(repo_id)
            if not db_success:
                logger.warning(f"Repository {repo_id} not found in database")
        except Exception as e:
            success = False
            logger.error(f"Database error while deleting repo {repo_id}: {e}")
        
        return success
    
    def Delete(self, request, context):
        """
        Delete a repository and all its associated resources
        """
        repo_id = request.repoId
        
        if not repo_id:
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details("Repository ID is required")
            return repodelete_pb2.RepoDeleteResponse(
                status=common_pb2.STATUS_ERROR,
                message="Repository ID is required",
                repoId=""
            )
        
        logger.info(f"Received delete request for repository: {repo_id}")
        
        try:
            # 1. Get repository information from database
            repo = self.db_manager.get_repository(repo_id)
            
            if not repo:
                logger.warning(f"Repository {repo_id} not found in database")
                return repodelete_pb2.RepoDeleteResponse(
                    status=common_pb2.STATUS_NOT_FOUND,
                    message=f"Repository {repo_id} not found",
                    repoId=repo_id
                )
            
            local_path = repo.local_path
            repo_url = repo.repo_url
            
            logger.info(f"Found repository {repo_id}: {repo_url} at {local_path}")
            
            # 2. Perform cleanup using the simplified method
            cleanup_success = self._cleanup_repository(repo_id, local_path)
            
            if cleanup_success:
                logger.info(f"Successfully deleted repository {repo_id}")
                return repodelete_pb2.RepoDeleteResponse(
                    status=common_pb2.STATUS_SUCCESS,
                    message=f"Repository {repo_id} deleted successfully",
                    repoId=repo_id
                )
            else:
                logger.error(f"Partial cleanup for repository {repo_id}")
                return repodelete_pb2.RepoDeleteResponse(
                    status=common_pb2.STATUS_ERROR,
                    message=f"Partial cleanup completed for repository {repo_id}. Some resources may remain.",
                    repoId=repo_id
                )
                
        except grpc.RpcError:
            # Re-raise gRPC errors
            raise
        except Exception as e:
            logger.error(f"Unexpected error deleting repository {repo_id}: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repodelete_pb2.RepoDeleteResponse(
                status=common_pb2.STATUS_ERROR,
                message=f"Error deleting repository: {str(e)}",
                repoId=repo_id
            )