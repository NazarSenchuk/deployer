import os
import tempfile
import shutil
import stat
import logging
import time
from typing import Optional, Tuple, Dict, List, Any
import pygit2
from datetime import datetime

logger = logging.getLogger(__name__)

class GitManager:
    def __init__(self, base_dir: str = "/tmp/repos"):
        self.base_dir = base_dir
        os.makedirs(base_dir, exist_ok=True)
        logger.info(f"GitManager initialized with base directory: {base_dir}")
    
    def _get_callbacks(self, ssh_key: Optional[str] = None) -> pygit2.RemoteCallbacks:
        """Create remote callbacks with optional SSH key authentication"""
        callbacks = pygit2.RemoteCallbacks()
        
        if ssh_key and os.path.exists(ssh_key):
            try:
                # SSH key authentication
                callbacks.credentials = pygit2.Keypair(
                    "git",  # username
                    ssh_key + ".pub" if os.path.exists(ssh_key + ".pub") else "",  # public key
                    ssh_key,  # private key
                    ""  # passphrase (if any)
                )
                logger.debug(f"SSH key authentication configured: {ssh_key}")
            except Exception as e:
                logger.warning(f"Failed to configure SSH credentials: {e}")
        
        # Add progress callbacks if needed
        callbacks.transfer_progress = self._transfer_progress_callback
        
        return callbacks
    
    def _transfer_progress_callback(self, progress):
        """Callback for git transfer progress"""
        if progress.received_objects % 100 == 0 or progress.received_objects == progress.total_objects:
            logger.debug(f"Transfer progress: {progress.received_objects}/{progress.total_objects} objects")
    
    def clone_repository(self, repo_url: str, branch: str = "main", 
                        ssh_key: Optional[str] = None, repo_id: Optional[str] = None) -> Tuple[str, str]:
        """Clone a git repository using pygit2 with robust error handling"""
        try:
            # Determine repository directory
            if repo_id:
                repo_dir = os.path.join(self.base_dir, repo_id)
                if os.path.exists(repo_dir):
                    raise Exception(f"Repository directory {repo_dir} already exists")
            else:
                repo_dir = tempfile.mkdtemp(dir=self.base_dir)
            
            # Prepare callbacks
            callbacks = self._get_callbacks(ssh_key)
            
            logger.info(f"Cloning {repo_url} to {repo_dir} (branch: {branch})")
            
            # Clone the repository with retry mechanism
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # Clone without specifying a branch - this will get the default branch
                    repo = pygit2.clone_repository(
                        repo_url,
                        repo_dir,
                        callbacks=callbacks
                    )
                    
                    # The repository is now cloned and on the default branch
                    # We don't need to checkout a specific branch for now
                    logger.info(f"Successfully cloned repository to {repo_dir}")
                    
                    break
                except pygit2.GitError as e:
                    if attempt == max_retries - 1:
                        raise
                    logger.warning(f"Clone attempt {attempt + 1} failed, retrying: {e}")
                    time.sleep(2)  # Wait before retry
            
            # Verify the clone was successful
            if not os.path.exists(os.path.join(repo_dir, '.git')):
                raise Exception("Clone completed but .git directory not found")
            
            # Get the latest commit hash
            latest_commit = repo.head.target.hex
            
            logger.info(f"Successfully cloned {repo_url}. Latest commit: {latest_commit}")
            
            return repo_dir, latest_commit
            
        except pygit2.GitError as e:
            logger.error(f"Git clone error: {e}")
            # Clean up on error
            if 'repo_dir' in locals() and os.path.exists(repo_dir):
                self.cleanup_repository(repo_dir)
            raise Exception(f"Git error: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error during clone: {e}")
            if 'repo_dir' in locals() and os.path.exists(repo_dir):
                self.cleanup_repository(repo_dir)
            raise Exception(f"Clone failed: {str(e)}")
    
    def fetch_repository(self, repo_dir: str, ssh_key: Optional[str] = None) -> Tuple[bool, str]:
        """Fetch updates for an existing repository"""
        try:
            if not os.path.exists(repo_dir):
                raise Exception(f"Repository directory {repo_dir} does not exist")
            
            repo = pygit2.Repository(repo_dir)
            callbacks = self._get_callbacks(ssh_key)
            
            # Get the remote
            for remote in repo.remotes:
                if remote.name == "origin":
                    logger.debug(f"Fetching updates from {remote.url}")
                    remote.fetch(callbacks=callbacks)
                    
                    # Check if there are updates
                    local_branch = repo.lookup_branch(repo.head.shorthand)
                    remote_branch_name = f"origin/{repo.head.shorthand}"
                    remote_branch = repo.lookup_branch(remote_branch_name, pygit2.GIT_BRANCH_REMOTE)
                    
                    if local_branch and remote_branch:
                        local_commit = local_branch.target
                        remote_commit = remote_branch.target
                        
                        if local_commit != remote_commit:
                            logger.info(f"Updates available: {local_commit.hex[:8]}... -> {remote_commit.hex[:8]}...")
                            
                            # Actually update the local branch to the remote commit
                            repo.checkout(remote_branch_name)
                            local_branch.set_target(remote_commit)
                            repo.head.set_target(remote_commit)
                            
                            logger.info(f"Updated local branch to {remote_commit.hex[:8]}...")
                            return True, remote_commit.hex
                        else:
                            logger.debug("Repository is up to date")
                            return False, local_commit.hex
            
            return False, repo.head.target.hex
            
        except pygit2.GitError as e:
            logger.error(f"Git fetch error: {e}")
            raise Exception(f"Failed to fetch repository: {str(e)}")
    
    def get_repo_info(self, repo_dir: str) -> Dict[str, Any]:
        """Get detailed information about a local repository"""
        try:
            if not os.path.exists(repo_dir):
                return {"error": "Repository directory does not exist"}
            
            repo = pygit2.Repository(repo_dir)
            
            info = {
                'branch': repo.head.shorthand if repo.head else None,
                'commit': repo.head.target.hex if repo.head else None,
                'is_bare': repo.is_bare,
                'is_empty': repo.is_empty,
                'remotes': {},
                'status': 'healthy'
            }
            
            # Get remote information
            for remote in repo.remotes:
                info['remotes'][remote.name] = {
                    'url': remote.url,
                    'fetch_url': remote.url
                }
            
            # Get commit information
            if repo.head:
                try:
                    commit = repo[repo.head.target]
                    info['commit_info'] = {
                        'message': commit.message.strip(),
                        'author': f"{commit.author.name} <{commit.author.email}>",
                        'committer': f"{commit.committer.name} <{commit.committer.email}>",
                        'time': datetime.fromtimestamp(commit.commit_time).isoformat(),
                        'timezone': commit.author.offset
                    }
                except Exception as e:
                    logger.warning(f"Error getting commit info: {e}")
                    info['commit_info'] = {'error': str(e)}
            
            # Get repository size
            try:
                info['size_bytes'] = self._get_repo_size(repo_dir)
            except Exception as e:
                logger.warning(f"Error calculating repo size: {e}")
            
            return info
            
        except Exception as e:
            logger.error(f"Error getting repo info: {e}")
            return {"error": str(e), "status": "error"}
    
    def _get_repo_size(self, repo_dir: str) -> int:
        """Calculate the size of the repository in bytes"""
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(repo_dir):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                if not os.path.islink(filepath):  # Skip symlinks
                    total_size += os.path.getsize(filepath)
        return total_size
    
    def read_file(self, repo_dir: str, file_path: str) -> Optional[str]:
        """Read a file from the repository with encoding detection"""
        try:
            repo = pygit2.Repository(repo_dir)
            
            # Try to get the file from HEAD (committed version)
            try:
                tree = repo[repo.head.target].tree
                entry = tree[file_path]
                blob = repo[entry.id]
                content = blob.data.decode('utf-8')
                logger.debug(f"Read file from git HEAD: {file_path}")
                return content
            except (KeyError, AttributeError):
                # File not found in HEAD, try working directory
                full_path = os.path.join(repo_dir, file_path)
                if os.path.exists(full_path) and os.path.isfile(full_path):
                    # Try different encodings
                    encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
                    for encoding in encodings:
                        try:
                            with open(full_path, 'r', encoding=encoding) as f:
                                content = f.read()
                            logger.debug(f"Read file from working directory: {file_path} (encoding: {encoding})")
                            return content
                        except UnicodeDecodeError:
                            continue
                    
                    # If all text encodings fail, try binary read
                    with open(full_path, 'rb') as f:
                        content = f.read()
                    logger.debug(f"Read binary file: {file_path}")
                    return content.decode('latin-1')  # Fallback decoding
                
                return None
                
        except Exception as e:
            logger.error(f"Error reading file {file_path}: {e}")
            return None
    
    def list_directory(self, repo_dir: str, dir_path: str = "") -> Dict[str, List[str]]:
        """List contents of a directory with detailed information"""
        try:
            repo = pygit2.Repository(repo_dir)
            result = {'files': [], 'directories': [], 'symlinks': []}
            
            full_path = os.path.join(repo_dir, dir_path) if dir_path else repo_dir
            
            # Check if path exists
            if not os.path.exists(full_path):
                return {'error': f"Path does not exist: {dir_path}", 'files': [], 'directories': []}
            
            # Get from git tree if in HEAD (shows committed state)
            try:
                tree = repo[repo.head.target].tree
                if dir_path:
                    current_tree = tree
                    for part in dir_path.split('/'):
                        if part:  # Skip empty parts
                            current_tree = repo[current_tree[part].id]
                
                for entry in current_tree:
                    entry_info = {
                        'name': entry.name,
                        'type': self._get_entry_type(entry.filemode),
                        'size': None,
                        'mode': oct(entry.filemode)
                    }
                    
                    if entry.filemode == pygit2.GIT_FILEMODE_TREE:
                        result['directories'].append(entry_info)
                    elif entry.filemode == pygit2.GIT_FILEMODE_LINK:
                        result['symlinks'].append(entry_info)
                    else:
                        result['files'].append(entry_info)
                        
            except (KeyError, AttributeError):
                # Fallback to filesystem listing
                pass
            
            # Always supplement with actual filesystem contents
            if os.path.exists(full_path) and os.path.isdir(full_path):
                for item in os.listdir(full_path):
                    item_path = os.path.join(full_path, item)
                    item_info = {
                        'name': item,
                        'type': 'directory' if os.path.isdir(item_path) else 'file',
                        'size': os.path.getsize(item_path) if os.path.isfile(item_path) else None,
                        'mode': oct(os.stat(item_path).st_mode) if os.path.exists(item_path) else None
                    }
                    
                    if os.path.isdir(item_path):
                        result['directories'].append(item_info)
                    elif os.path.isfile(item_path):
                        result['files'].append(item_info)
                    elif os.path.islink(item_path):
                        result['symlinks'].append(item_info)
            
            return result
            
        except Exception as e:
            logger.error(f"Error listing directory {dir_path}: {e}")
            return {'error': str(e), 'files': [], 'directories': []}
    
    def _get_entry_type(self, filemode: int) -> str:
        """Convert git filemode to human-readable type"""
        if filemode == pygit2.GIT_FILEMODE_TREE:
            return "directory"
        elif filemode == pygit2.GIT_FILEMODE_BLOB:
            return "file"
        elif filemode == pygit2.GIT_FILEMODE_LINK:
            return "symlink"
        elif filemode == pygit2.GIT_FILEMODE_BLOB_EXECUTABLE:
            return "executable"
        else:
            return "unknown"
    
    def cleanup_repository(self, repo_dir: str):
        """Safely remove a repository directory with retry mechanism"""
        try:
            if os.path.exists(repo_dir):
                # Make sure we can delete read-only files (.git objects can be read-only)
                def remove_readonly(func, path, _):
                    os.chmod(path, stat.S_IWRITE)
                    func(path)
                
                # Retry mechanism for stubborn files
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        shutil.rmtree(repo_dir, onerror=remove_readonly)
                        logger.info(f"Cleaned up repository directory: {repo_dir}")
                        return
                    except Exception as e:
                        if attempt == max_retries - 1:
                            raise
                        logger.warning(f"Cleanup attempt {attempt + 1} failed, retrying: {e}")
                        time.sleep(1)
                
        except Exception as e:
            logger.error(f"Error cleaning up repository {repo_dir}: {e}")
            raise
    
    def get_branches(self, repo_dir: str) -> List[Dict[str, str]]:
        """Get list of all branches in the repository"""
        try:
            repo = pygit2.Repository(repo_dir)
            branches = []
            
            # Local branches
            for branch in repo.branches.local:
                b = repo.branches[branch]
                branches.append({
                    'name': branch,
                    'type': 'local',
                    'commit': b.target.hex,
                    'is_head': b == repo.head
                })
            
            # Remote branches
            for branch in repo.branches.remote:
                b = repo.branches[branch]
                branches.append({
                    'name': branch,
                    'type': 'remote',
                    'commit': b.target.hex,
                    'is_head': False
                })
            
            return branches
            
        except Exception as e:
            logger.error(f"Error getting branches: {e}")
            return []
    
    def checkout_branch(self, repo_dir: str, branch_name: str) -> bool:
        """Checkout a specific branch"""
        try:
            repo = pygit2.Repository(repo_dir)
            branch = repo.lookup_branch(branch_name)
            
            if branch:
                repo.checkout(branch)
                logger.info(f"Checked out branch: {branch_name}")
                return True
            else:
                logger.warning(f"Branch not found: {branch_name}")
                return False
                
        except Exception as e:
            logger.error(f"Error checking out branch {branch_name}: {e}")
            return False

# Singleton instance for easy access
git_manager = GitManager()