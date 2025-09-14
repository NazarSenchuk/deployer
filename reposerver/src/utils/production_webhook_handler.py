#!/usr/bin/env python3
"""
Production-ready webhook handler with security and reliability features
"""

import json
import hmac
import hashlib
import logging
import os
import time
from typing import Optional, Dict, Any, List
from collections import defaultdict
from config.settings import Settings
from utils.git_utils import GitManager
from utils.db_utils import DatabaseManager

logger = logging.getLogger(__name__)

class RateLimiter:
    """Simple rate limiter for webhook requests"""
    
    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)
    
    def is_allowed(self, ip: str) -> bool:
        """Check if IP is allowed to make requests"""
        now = time.time()
        
        # Clean old requests
        self.requests[ip] = [
            req_time for req_time in self.requests[ip] 
            if now - req_time < self.window_seconds
        ]
        
        # Check if under limit
        if len(self.requests[ip]) >= self.max_requests:
            logger.warning(f"Rate limit exceeded for IP: {ip}")
            return False
        
        # Record this request
        self.requests[ip].append(now)
        return True

class ProductionWebhookHandler:
    """Production-ready webhook handler with security and reliability features"""
    
    def __init__(self, settings: Settings, git_manager: GitManager, db_manager: DatabaseManager):
        self.settings = settings
        self.git_manager = git_manager
        self.db_manager = db_manager
        self.rate_limiter = RateLimiter(
            max_requests=getattr(settings.webhook, 'max_requests_per_minute', 100),
            window_seconds=60
        )
        
        # GitHub IP ranges for whitelisting
        self.github_ips = [
            "140.82.112.0/20",
            "185.199.108.0/22", 
            "192.30.252.0/22"
        ]
    
    def process_webhook(self, repo_id: str, payload: str, signature: str = None, 
                       client_ip: str = None, event_type: str = "push") -> Dict[str, Any]:
        """Process incoming webhook with production features"""
        start_time = time.time()
        
        try:
            # Rate limiting
            if client_ip and not self.rate_limiter.is_allowed(client_ip):
                return {
                    "success": False,
                    "error": "Rate limit exceeded",
                    "status_code": 429
                }
            
            # IP whitelisting (if enabled)
            if client_ip and getattr(self.settings.webhook, 'enable_ip_whitelist', False):
                if not self._is_github_ip(client_ip):
                    logger.warning(f"Webhook from non-GitHub IP: {client_ip}")
                    return {
                        "success": False,
                        "error": "Unauthorized IP",
                        "status_code": 403
                    }
            
            # Validate webhook is enabled
            if not self.settings.webhook.enabled:
                logger.warning("Webhook processing is disabled")
                return {
                    "success": False,
                    "error": "Webhook processing disabled",
                    "status_code": 503
                }
            
            # Validate signature
            if signature and not self._validate_signature(payload, signature):
                logger.warning(f"Invalid webhook signature for repository {repo_id}")
                return {
                    "success": False,
                    "error": "Invalid signature",
                    "status_code": 401
                }
            
            # Get repository
            repo = self.db_manager.get_repository(repo_id)
            if not repo:
                logger.error(f"Repository {repo_id} not found")
                return {
                    "success": False,
                    "error": "Repository not found",
                    "status_code": 404
                }
            
            # Check if repository is in webhook mode
            if repo.watch_mode != "webhook":
                logger.warning(f"Repository {repo_id} is not in webhook mode")
                return {
                    "success": False,
                    "error": "Repository not in webhook mode",
                    "status_code": 400
                }
            
            # Parse payload
            try:
                payload_data = json.loads(payload)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON payload for repository {repo_id}: {e}")
                return {
                    "success": False,
                    "error": "Invalid JSON payload",
                    "status_code": 400
                }
            
            # Process the webhook
            result = self._process_webhook_payload(repo, payload_data, event_type)
            
            # Log metrics
            duration = time.time() - start_time
            logger.info(f"Webhook processed for {repo_id} in {duration:.3f}s - Success: {result['success']}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing webhook for repository {repo_id}: {e}")
            return {
                "success": False,
                "error": f"Internal server error: {str(e)}",
                "status_code": 500
            }
    
    def find_repository_by_github_name(self, github_repo_name: str) -> Optional[str]:
        """Find repository ID by GitHub repository name"""
        try:
            session = self.db_manager.Session()
            try:
                # Look for repositories with GitHub URLs containing the repo name
                repo = session.query(self.db_manager.Repository).filter(
                    self.db_manager.Repository.repo_url.like(f'%github.com/{github_repo_name}%')
                ).first()
                
                if repo:
                    logger.info(f"Found repository {repo.repo_id} for GitHub repo {github_repo_name}")
                    return repo.repo_id
                else:
                    logger.warning(f"No repository found for GitHub repo {github_repo_name}")
                    return None
                    
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"Error finding repository by GitHub name {github_repo_name}: {e}")
            return None
    
    def _validate_signature(self, payload: str, signature: str) -> bool:
        """Validate webhook signature using HMAC"""
        try:
            # GitHub sends signature as "sha256=hash"
            if not signature.startswith('sha256='):
                logger.warning("Invalid signature format - missing sha256= prefix")
                return False
            
            # Remove sha256= prefix
            signature = signature[7:]
            
            # Create expected signature
            expected_signature = hmac.new(
                self.settings.webhook.secret.encode('utf-8'),
                payload.encode('utf-8'),
                hashlib.sha256
            ).hexdigest()
            
            # Constant time comparison to prevent timing attacks
            is_valid = hmac.compare_digest(signature, expected_signature)
            
            if not is_valid:
                logger.warning("Webhook signature validation failed")
            
            return is_valid
            
        except Exception as e:
            logger.error(f"Error validating webhook signature: {e}")
            return False
    
    def _is_github_ip(self, ip: str) -> bool:
        """Check if IP is from GitHub (simplified check)"""
        try:
            import ipaddress
            
            for cidr in self.github_ips:
                if ipaddress.ip_address(ip) in ipaddress.ip_network(cidr):
                    return True
            return False
        except Exception as e:
            logger.error(f"Error checking IP whitelist: {e}")
            return False
    
    def _process_webhook_payload(self, repo, payload_data: Dict[str, Any], event_type: str) -> Dict[str, Any]:
        """Process webhook payload and update repository"""
        try:
            logger.info(f"Processing {event_type} webhook for repository {repo.repo_id}")
            
            # Check if repository directory exists
            if not os.path.exists(repo.local_path):
                logger.warning(f"Repository directory not found: {repo.local_path}")
                return {
                    "success": False,
                    "error": "Repository directory not found",
                    "status_code": 500
                }
            
            # Only process push events for now
            if event_type != "push":
                logger.info(f"Skipping non-push event: {event_type}")
                return {
                    "success": True,
                    "message": f"Event {event_type} ignored",
                    "status_code": 200
                }
            
            # Fetch updates
            has_updates, latest_commit = self.git_manager.fetch_repository(
                repo.local_path, 
                ssh_key=None
            )
            
            if has_updates:
                logger.info(f"Repository {repo.repo_id} updated via webhook: {latest_commit[:8]}...")
                
                # Get repository info
                repo_info = self.git_manager.get_repo_info(repo.local_path)
                
                # Update database
                self.db_manager.update_repository_commit(
                    repo.repo_id, 
                    latest_commit, 
                    repo_info
                )
                
                return {
                    "success": True,
                    "message": f"Repository updated to commit {latest_commit[:8]}...",
                    "status_code": 200,
                    "updated": True,
                    "commit": latest_commit
                }
            else:
                logger.info(f"Repository {repo.repo_id} is already up to date")
                return {
                    "success": True,
                    "message": "Repository is already up to date",
                    "status_code": 200,
                    "updated": False
                }
                
        except Exception as e:
            logger.error(f"Error processing webhook payload for repository {repo.repo_id}: {e}")
            return {
                "success": False,
                "error": f"Failed to process webhook: {str(e)}",
                "status_code": 500
            }

# Global webhook handler instance
_production_webhook_handler = None

def get_production_webhook_handler(settings: Settings, git_manager: GitManager, db_manager: DatabaseManager) -> ProductionWebhookHandler:
    """Get or create the global production webhook handler instance"""
    global _production_webhook_handler
    if _production_webhook_handler is None:
        _production_webhook_handler = ProductionWebhookHandler(settings, git_manager, db_manager)
    return _production_webhook_handler
