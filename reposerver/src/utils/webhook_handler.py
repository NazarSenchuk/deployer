#!/usr/bin/env python3

"""
Simple Webhook Handler for processing webhook notifications
"""

import json
import hmac
import hashlib
import logging
import os
from typing import Optional, Dict, Any
from config.settings import Settings
from utils.git_utils import GitManager
from utils.db_utils import DatabaseManager

logger = logging.getLogger(__name__)

class WebhookHandler:
    """Simple webhook handler for processing external webhook notifications"""
    
    def __init__(self, settings: Settings, git_manager: GitManager, db_manager: DatabaseManager):
        self.settings = settings
        self.git_manager = git_manager
        self.db_manager = db_manager
    
    def process_webhook(self, repo_id: str, payload: str, signature: str = None) -> bool:
        """Process incoming webhook for a repository"""
        try:
            if not self.settings.webhook.enabled:
                logger.warning("Webhook processing is disabled")
                return False
            
            # Validate signature if provided
            if signature and not self._validate_signature(payload, signature):
                logger.warning(f"Invalid webhook signature for repository {repo_id}")
                return False
            
            # Get repository
            repo = self.db_manager.get_repository(repo_id)
            if not repo:
                logger.error(f"Repository {repo_id} not found")
                return False
            
            # Check if repository is in webhook mode
            if repo.watch_mode != "webhook":
                logger.warning(f"Repository {repo_id} is not in webhook mode")
                return False
            
            # Parse payload
            try:
                payload_data = json.loads(payload)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON payload for repository {repo_id}: {e}")
                return False
            
            # Process the webhook
            return self._process_webhook_payload(repo, payload_data)
            
        except Exception as e:
            logger.error(f"Error processing webhook for repository {repo_id}: {e}")
            return False
    
    def _validate_signature(self, payload: str, signature: str) -> bool:
        """Validate webhook signature using HMAC"""
        try:
            expected_signature = hmac.new(
                self.settings.webhook.secret.encode('utf-8'),
                payload.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            # Compare signatures (constant time comparison)
            return hmac.compare_digest(signature, expected_signature)
            
        except Exception as e:
            logger.error(f"Error validating webhook signature: {e}")
            return False
    
    def _process_webhook_payload(self, repo, payload_data: Dict[str, Any]) -> bool:
        """Process webhook payload and update repository"""
        try:
            logger.info(f"Processing webhook for repository {repo.repo_id}")
            
            # Check if repository directory exists
            if not os.path.exists(repo.local_path):
                logger.warning(f"Repository directory not found: {repo.local_path}")
                return False
            
            # Fetch updates
            has_updates, latest_commit = self.git_manager.fetch_repository(repo.local_path)
            
            if has_updates:
                logger.info(f"Repository {repo.repo_id} updated via webhook: {latest_commit}")
                
                # Get repository info
                repo_info = self.git_manager.get_repo_info(repo.local_path)
                
                # Update database
                self.db_manager.update_repository_commit(
                    repo.repo_id, 
                    latest_commit, 
                    repo_info
                )
                
                logger.info(f"Updated repository {repo.repo_id} to commit {latest_commit}")
                return True
            else:
                logger.info(f"Repository {repo.repo_id} is already up to date")
                return True
                
        except Exception as e:
            logger.error(f"Error processing webhook payload for repository {repo.repo_id}: {e}")
            return False

# Global webhook handler instance
_webhook_handler = None

def get_webhook_handler(settings: Settings, git_manager: GitManager, db_manager: DatabaseManager) -> WebhookHandler:
    """Get or create the global webhook handler instance"""
    global _webhook_handler
    if _webhook_handler is None:
        _webhook_handler = WebhookHandler(settings, git_manager, db_manager)
    return _webhook_handler
