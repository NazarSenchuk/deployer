import grpc
import os
from generated import reporeader_pb2
from generated import reporeader_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from typing import Optional

class ReaderService(BaseService, reporeader_pb2_grpc.RepoReaderServiceServicer):
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
    
    def Read(self, request, context):
        try:
            if not request.repoid or not request.filepath:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID and file path are required")
                return reporeader_pb2.RepoReaderResponse(
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID and file path are required"
                )
            
            # Get repository from database
            repo = self.db_manager.get_repository(request.repoid)
            if not repo:
                return reporeader_pb2.RepoReaderResponse(
                    status=common_pb2.STATUS_NOT_FOUND,
                    message=f"Repository {request.repoid} not found"
                )
            
            # Check if file or directory
            full_path = os.path.join(repo.local_path, request.filepath)
            
            if os.path.isdir(full_path):
                # It's a directory - list contents
                contents = self.git_manager.list_directory(repo.local_path, request.filepath)
                return reporeader_pb2.RepoReaderResponse(
                    status=common_pb2.STATUS_SUCCESS,
                    message=f"Directory contents for {request.filepath}",
                    dir=common_pb2.DirEntry(
                        name=os.path.basename(request.filepath),
                        path=request.filepath,
                        content=str(contents),  # Convert to string for now
                        size=0
                    )
                )
            else:
                # It's a file - read content
                content = self.git_manager.read_file(repo.local_path, request.filepath)
                if content is None:
                    return reporeader_pb2.RepoReaderResponse(
                        status=common_pb2.STATUS_NOT_FOUND,
                        message=f"File {request.filepath} not found"
                    )
                
                return reporeader_pb2.RepoReaderResponse(
                    status=common_pb2.STATUS_SUCCESS,
                    message=f"File content for {request.filepath}",
                    file=common_pb2.FileContent(
                        content=content,
                        encoding="utf-8",
                        size=len(content),
                        mime_type="text/plain"
                    )
                )
            
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return reporeader_pb2.RepoReaderResponse(
                status=common_pb2.STATUS_ERROR,
                message=f"Error reading from repository: {str(e)}"
            )