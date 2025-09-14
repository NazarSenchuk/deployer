#!/usr/bin/env python3

import grpc
import uuid
from generated import common_pb2
from services.base_service import BaseService
from config.settings import Settings
from utils.ssh_manager import SSHKeyManager
from typing import Optional

class SSHKeyService(BaseService):
    """Service for managing SSH keys"""
    
    def __init__(self, git_manager=None, db_manager=None, settings: Optional[Settings] = None):
        super().__init__(git_manager, db_manager, settings)
        self.ssh_manager = SSHKeyManager(db_manager)
    
    def add_ssh_key(self, name: str, public_key: str, private_key: str, 
                   key_type: str = "rsa", metadata: Optional[dict] = None) -> str:
        """
        Add a new SSH key to the system
        
        Args:
            name: Human-readable name for the key
            public_key: Public key content
            private_key: Private key content
            key_type: Type of key (rsa, ed25519, ecdsa, etc.)
            metadata: Additional metadata about the key
            
        Returns:
            key_id: Unique identifier for the stored key
        """
        try:
            key_id = self.ssh_manager.add_ssh_key(
                name=name,
                public_key=public_key,
                private_key=private_key,
                key_type=key_type,
                metadata=metadata
            )
            
            self.logger.info(f"Added SSH key '{name}' with ID: {key_id}")
            return key_id
            
        except Exception as e:
            self.logger.error(f"Failed to add SSH key '{name}': {e}")
            raise
    
    def list_ssh_keys(self) -> list:
        """List all SSH keys"""
        try:
            return self.ssh_manager.list_ssh_keys()
        except Exception as e:
            self.logger.error(f"Failed to list SSH keys: {e}")
            return []
    
    def get_ssh_key(self, key_id: str) -> Optional[dict]:
        """Get SSH key by ID"""
        try:
            ssh_key = self.db_manager.get_ssh_key(key_id)
            if ssh_key:
                return {
                    'key_id': ssh_key.key_id,
                    'name': ssh_key.name,
                    'key_type': ssh_key.key_type,
                    'fingerprint': ssh_key.fingerprint,
                    'is_active': ssh_key.is_active,
                    'created_at': ssh_key.created_at.isoformat(),
                    'metadata': ssh_key.metadata
                }
            return None
        except Exception as e:
            self.logger.error(f"Failed to get SSH key {key_id}: {e}")
            return None
    
    def delete_ssh_key(self, key_id: str) -> bool:
        """Delete (deactivate) an SSH key"""
        try:
            result = self.ssh_manager.delete_ssh_key(key_id)
            if result:
                self.logger.info(f"Deleted SSH key {key_id}")
            return result
        except Exception as e:
            self.logger.error(f"Failed to delete SSH key {key_id}: {e}")
            return False
    
    def generate_ssh_key_pair(self, name: str, key_type: str = "ed25519", 
                            comment: str = "") -> tuple:
        """
        Generate a new SSH key pair
        
        Args:
            name: Name for the key
            key_type: Type of key to generate (rsa, ed25519, ecdsa)
            comment: Comment for the key
            
        Returns:
            Tuple of (key_id, public_key, private_key)
        """
        try:
            # Generate key pair
            public_key, private_key = self.ssh_manager.generate_ssh_key_pair(
                key_type=key_type,
                comment=comment
            )
            
            # Add to database
            key_id = self.ssh_manager.add_ssh_key(
                name=name,
                public_key=public_key,
                private_key=private_key,
                key_type=key_type,
                metadata={
                    'comment': comment,
                    'generated': True
                }
            )
            
            self.logger.info(f"Generated SSH key pair '{name}' with ID: {key_id}")
            return key_id, public_key, private_key
            
        except Exception as e:
            self.logger.error(f"Failed to generate SSH key pair '{name}': {e}")
            raise
    
    def validate_ssh_key(self, public_key: str, private_key: str) -> bool:
        """Validate that public and private keys are a matching pair"""
        try:
            return self.ssh_manager._validate_key_pair(public_key, private_key)
        except Exception as e:
            self.logger.error(f"Failed to validate SSH key pair: {e}")
            return False
