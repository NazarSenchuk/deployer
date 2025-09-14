#!/usr/bin/env python3

import grpc
import uuid
import json
import hmac
import hashlib
import logging
from typing import Optional, Dict, List
from datetime import datetime
from generated import repowebhook_pb2
from generated import repowebhook_pb2_grpc
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from utils.git_utils import GitManager

logger = logging.getLogger(__name__)

class WebhookService(BaseService, repowebhook_pb2_grpc.RepoWebhookServiceServicer):
    """Service for handling webhook notifications from external services"""
    
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
        self.git_manager = git_manager or GitManager()
        self.webhooks: Dict[str, Dict] = {}  # webhook_id -> webhook_info
        self.repo_webhooks: Dict[str, List[str]] = {}  # repo_id -> list of webhook_ids
    
    def AddWebhook(self, request, context):
        """Add a webhook configuration for a repository"""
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
            
            # Generate webhook ID
            webhook_id = str(uuid.uuid4())
            
            # Create webhook configuration
            webhook_info = {
                'webhook_id': webhook_id,
                'repo_id': request.repo_id,
                'webhook_url': request.webhook_url,
                'secret': request.secret,
                'events': list(request.events) if request.events else ['push'],
                'is_active': True,
                'created_at': datetime.utcnow().timestamp()
            }
            
            # Store webhook
            self.webhooks[webhook_id] = webhook_info
            
            # Add to repo webhooks mapping
            if request.repo_id not in self.repo_webhooks:
                self.repo_webhooks[request.repo_id] = []
            self.repo_webhooks[request.repo_id].append(webhook_id)
            
            logger.info(f"Added webhook {webhook_id} for repository {request.repo_id}")
            
            return repowebhook_pb2.AddWebhookResponse(
                repo_id=request.repo_id,
                webhook_id=webhook_id,
                status=common_pb2.STATUS_SUCCESS,
                message="Webhook added successfully"
            )
            
        except Exception as e:
            logger.error(f"Error adding webhook: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowebhook_pb2.AddWebhookResponse(
                repo_id=request.repo_id if request.repo_id else "",
                webhook_id="",
                status=common_pb2.STATUS_ERROR,
                message=f"Error adding webhook: {str(e)}"
            )
    
    def RemoveWebhook(self, request, context):
        """Remove a webhook configuration"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowebhook_pb2.RemoveWebhookResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            webhook_id = request.webhook_id
            if not webhook_id:
                # Find webhook by repo_id
                if request.repo_id in self.repo_webhooks:
                    webhook_ids = self.repo_webhooks[request.repo_id]
                    if webhook_ids:
                        webhook_id = webhook_ids[0]  # Remove first webhook
            
            if not webhook_id or webhook_id not in self.webhooks:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Webhook not found")
                return repowebhook_pb2.RemoveWebhookResponse(
            repo_id=request.repo_id,
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Webhook not found"
                )
            
            # Remove webhook
            webhook_info = self.webhooks[webhook_id]
            repo_id = webhook_info['repo_id']
            
            del self.webhooks[webhook_id]
            
            # Remove from repo webhooks mapping
            if repo_id in self.repo_webhooks:
                if webhook_id in self.repo_webhooks[repo_id]:
                    self.repo_webhooks[repo_id].remove(webhook_id)
                if not self.repo_webhooks[repo_id]:
                    del self.repo_webhooks[repo_id]
            
            logger.info(f"Removed webhook {webhook_id} for repository {repo_id}")
            
            return repowebhook_pb2.RemoveWebhookResponse(
                repo_id=repo_id,
            status=common_pb2.STATUS_SUCCESS,
                message="Webhook removed successfully"
            )
            
        except Exception as e:
            logger.error(f"Error removing webhook: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return repowebhook_pb2.RemoveWebhookResponse(
                repo_id=request.repo_id if request.repo_id else "",
                status=common_pb2.STATUS_ERROR,
                message=f"Error removing webhook: {str(e)}"
            )
    
    def ProcessWebhook(self, request, context):
        """Process incoming webhook from external service"""
        try:
            if not request.repo_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Repository ID is required")
                return repowebhook_pb2.ProcessWebhookResponse(
                    repo_id="",
                    status=common_pb2.STATUS_ERROR,
                    message="Repository ID is required"
                )
            
            # Check if repository exists
            repo = self.db_manager.get_repository(request.repo_id)
            if not repo:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details("Repository not found")
                return repowebhook_pb2.ProcessWebhookResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_NOT_FOUND,
                    message="Repository not found"
                )
            
            # Validate webhook signature if provided
            if request.signature:
                if not self._validate_webhook_signature(request.payload, request.signature, request.repo_id):
                    context.set_code(grpc.StatusCode.UNAUTHENTICATED)
                    context.set_details("Invalid webhook signature")
                    return repowebhook_pb2.ProcessWebhookResponse(
                        repo_id=request.repo_id,
                        status=common_pb2.STATUS_ERROR,
                        message="Invalid webhook signature"
                    )
            
            # Parse webhook payload
            try:
                payload = json.loads(request.payload)
            except json.JSONDecodeError as e:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details("Invalid JSON payload")
                return repowebhook_pb2.ProcessWebhookResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_ERROR,
                    message="Invalid JSON payload"
                )
            
            # Process based on event type
            success = self._process_webhook_event(
                request.repo_id, 
                request.event_type, 
                payload
            )
            
            if success:
                logger.info(f"Processed webhook for repository {request.repo_id}, event: {request.event_type}")
                return repowebhook_pb2.ProcessWebhookResponse(
            repo_id=request.repo_id,
            status=common_pb2.STATUS_SUCCESS,
                    message="Webhook processed successfully"
                )
            else:
                return repowebhook_pb2.ProcessWebhookResponse(
                    repo_id=request.repo_id,
                    status=common_pb2.STATUS_ERROR,
                    message="Failed to process webhook event"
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
        """List webhook configurations"""
        try:
            webhook_infos = []
            
            # Filter by repo_id if provided
            webhooks_to_list = []
            if request.repo_id:
                if request.repo_id in self.repo_webhooks:
                    webhook_ids = self.repo_webhooks[request.repo_id]
                    webhooks_to_list = [self.webhooks[wid] for wid in webhook_ids if wid in self.webhooks]
                else:
                    webhooks_to_list = []
            else:
                webhooks_to_list = list(self.webhooks.values())
            
            for webhook_info in webhooks_to_list:
                webhook_infos.append(repowebhook_pb2.WebhookInfo(
                    webhook_id=webhook_info['webhook_id'],
                    repo_id=webhook_info['repo_id'],
                    webhook_url=webhook_info['webhook_url'],
                    events=webhook_info['events'],
                    is_active=webhook_info['is_active'],
                    created_at=int(webhook_info['created_at'])
                ))
            
            return repowebhook_pb2.ListWebhooksResponse(
                webhooks=webhook_infos,
                status=common_pb2.STATUS_SUCCESS,
                message=f"Found {len(webhook_infos)} webhooks"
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
    
    def _validate_webhook_signature(self, payload: str, signature: str, repo_id: str) -> bool:
        """Validate webhook signature using HMAC"""
        try:
            # Find webhook secret for this repo
            webhook_secret = None
            if repo_id in self.repo_webhooks:
                for webhook_id in self.repo_webhooks[repo_id]:
                    if webhook_id in self.webhooks:
                        webhook_secret = self.webhooks[webhook_id].get('secret')
                        if webhook_secret:
                            break
            
            if not webhook_secret:
                logger.warning(f"No webhook secret found for repository {repo_id}")
                return False
            
            # Calculate expected signature
            expected_signature = hmac.new(
                webhook_secret.encode('utf-8'),
                payload.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            # Compare signatures (constant time comparison)
            return hmac.compare_digest(signature, expected_signature)
            
        except Exception as e:
            logger.error(f"Error validating webhook signature: {e}")
            return False
    
    def _process_webhook_event(self, repo_id: str, event_type: str, payload: Dict) -> bool:
        """Process webhook event and update repository"""
        try:
            repo = self.db_manager.get_repository(repo_id)
            if not repo:
                return False
            
            # Handle different event types
            if event_type == "push":
                return self._handle_push_event(repo_id, payload)
            elif event_type == "pull_request":
                return self._handle_pull_request_event(repo_id, payload)
            else:
                logger.info(f"Unhandled webhook event type: {event_type}")
                return True  # Don't fail for unknown event types
            
        except Exception as e:
            logger.error(f"Error processing webhook event: {e}")
            return False
    
    def _handle_push_event(self, repo_id: str, payload: Dict) -> bool:
        """Handle push event from webhook"""
        try:
            repo = self.db_manager.get_repository(repo_id)
            if not repo:
                return False
            
            # Fetch latest changes
            has_updates, latest_commit = self.git_manager.fetch_repository(repo.local_path)
            
            if has_updates:
                # Update repository info
                repo_info = self.git_manager.get_repo_info(repo.local_path)
                
                # Update database
                self.db_manager.update_repository_commit(repo_id, latest_commit, repo_info)
                
                logger.info(f"Repository {repo_id} updated via webhook, commit: {latest_commit}")
                return True
            else:
                logger.info(f"Repository {repo_id} is already up to date")
                return True
                
        except Exception as e:
            logger.error(f"Error handling push event: {e}")
            return False
    
    def _handle_pull_request_event(self, repo_id: str, payload: Dict) -> bool:
        """Handle pull request event from webhook"""
        try:
            # For now, just log the event
            # In the future, you might want to handle PR-specific logic
            action = payload.get('action', 'unknown')
            pr_number = payload.get('pull_request', {}).get('number', 'unknown')
            
            logger.info(f"Pull request {action} event for repository {repo_id}, PR #{pr_number}")
            return True
            
        except Exception as e:
            logger.error(f"Error handling pull request event: {e}")
            return False