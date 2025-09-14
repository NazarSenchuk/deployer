#!/usr/bin/env python3

"""
Simple Webhook Service - just sets repository webhook mode and processes webhooks
"""

import grpc
import logging
from generated import repowebhook_pb2
from generated import repowebhook_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from utils.webhook_handler import get_webhook_handler
from typing import Optional

logger = logging.getLogger(__name__)

class SimpleWebhookService(BaseService, repowebhook_pb2_grpc.RepoWebhookServiceServicer):
    """Simple webhook service that sets repository webhook mode and processes webhooks"""
    
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
        self.webhook_handler = get_webhook_handler(settings, git_manager, db_manager)
    
    def AddWebhook(self, request, context):
        """Set repository to webhook mode"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowebhook_pb2.AddWebhookResponse(
                    repo_id="",
                    webhook_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Check if repository exists
            repo = self.db_manager.get_repository(request.repo_id)
            if not repo:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository not found")
                return repowebhook_pb2.AddWebhookResponse(
                    repo_id=request.repo_id,
                    webhook_id="",
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Repository not found"
                )
            
            # Set repository to webhook mode
            success = self.db_manager.update_repository_watch_mode(request.repo_id, "webhook")
            
            if success:
                logger.info(f"Set repository {request.repo_id} to webhook mode")
                return repowebhook_pb2.AddWebhookResponse(
                    repo_id=request.repo_id,
                    webhook_id=request.repo_id,  # Use repo_id as webhook_id for simplicity
                    status=common_pb2.STATUS_SUCCESS,
                    message="Repository set to webhook mode"
                )
            else:
                return repowebhook_pb2.AddWebhookResponse(
                    repo_id=request.repo_id,
                    webhook_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Failed to set webhook mode"
                )
            
        except Exception as e:
            logger.error(f"Error setting webhook mode: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowebhook_pb2.AddWebhookResponse(
                repo_id=request.repo_id if request.repo_id else "",
                webhook_id="",
                status=common_pb2.STATUS_ERROR,
                message=f"Error setting webhook mode: {str(e)}"
            )
    
    def RemoveWebhook(self, request, context):
        """Remove repository from webhook mode"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowebhook_pb2.RemoveWebhookResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Set repository to none mode
            success = self.db_manager.update_repository_watch_mode(request.repo_id, "none")
            
            if success:
                logger.info(f"Removed repository {request.repo_id} from webhook mode")
                return repowebhook_pb2.RemoveWebhookResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_SUCCESS,
                    message="Repository removed from webhook mode"
                )
            else:
                return repowebhook_pb2.RemoveWebhookResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_ERROR,
                    message="Failed to remove webhook mode"
                )
            
        except Exception as e:
            logger.error(f"Error removing webhook mode: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowebhook_pb2.RemoveWebhookResponse(
                repo_id=request.repo_id if request.repo_id else "",
                status=common_pb2.STATUS_ERROR,
                message=f"Error removing webhook mode: {str(e)}"
            )
    
    def ProcessWebhook(self, request, context):
        """Process incoming webhook"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowebhook_pb2.ProcessWebhookResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Process webhook
            success = self.webhook_handler.process_webhook(
                request.repo_id,
                request.payload,
                request.signature
            )
            
            if success:
                return repowebhook_pb2.ProcessWebhookResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_SUCCESS,
                    message="Webhook processed successfully"
                )
            else:
                return repowebhook_pb2.ProcessWebhookResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_ERROR,
                    message="Failed to process webhook"
                )
            
        except Exception as e:
            logger.error(f"Error processing webhook: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowebhook_pb2.ProcessWebhookResponse(
                repo_id=request.repo_id if request.repo_id else "",
                status=common_pb2.STATUS_ERROR,
                message=f"Error processing webhook: {str(e)}"
            )
    
    def ListWebhooks(self, request, context):
        """List repositories in webhook mode"""
        try:
            webhook_repos = self.db_manager.get_repositories_by_watch_mode("webhook")
            
            webhook_infos = []
            for repo in webhook_repos:
                webhook_infos.append(repowebhook_pb2.WebhookInfo(
                    webhook_id=repo.repo_id,
                    repo_id=repo.repo_id,
                    webhook_url=f"http://your-server.com/webhook/{repo.repo_id}",
                    events=["push"],
                    is_active=repo.is_active,
                    created_at=int(repo.created_at.timestamp())
                ))
            
            return repowebhook_pb2.ListWebhooksResponse(
                webhooks=webhook_infos,
                status=common_pb2.STATUS_SUCCESS,
                message=f"Found {len(webhook_infos)} repositories in webhook mode"
            )
            
        except Exception as e:
            logger.error(f"Error listing webhooks: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowebhook_pb2.ListWebhooksResponse(
                webhooks=[],
                status=common_pb2.STATUS_ERROR,
                message=f"Error listing webhooks: {str(e)}"
            )
