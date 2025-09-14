#!/usr/bin/env python3
"""
Repository Server Management Script
Provides commands to start, stop, test, and manage the server
"""

import os
import sys
import subprocess
import argparse
import time
import signal
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from config.settings import Settings

class ServerManager:
    """Manages the repository server lifecycle"""
    
    def __init__(self):
        self.pid_file = "repo_server.pid"
        self.log_file = "repo_server.log"
        self.config_file = "config.yaml"
    
    def start(self, config_file=None, host=None, port=None, webhook_port=None, debug=False):
        """Start the unified server"""
        print("🚀 Starting Repository Server...")
        
        # Check if already running
        if self.is_running():
            print("❌ Server is already running!")
            return False
        
        # Build command
        cmd = [sys.executable, "bin/simple_unified_server.py"]
        
        if config_file:
            cmd.extend(["--config", config_file])
        if host:
            cmd.extend(["--host", host])
        if port:
            cmd.extend(["--port", str(port)])
        if webhook_port:
            cmd.extend(["--webhook-port", str(webhook_port)])
        if debug:
            cmd.append("--debug")
        
        # Start server
        try:
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            
            # Write PID to file
            with open(self.pid_file, 'w') as f:
                f.write(str(process.pid))
            
            # Wait a moment to check if it started successfully
            time.sleep(2)
            
            if self.is_running():
                print("✅ Server started successfully!")
                print(f"📡 gRPC Server: {host or 'localhost'}:{port or 50051}")
                print(f"🌐 Webhook Gateway: http://localhost:{webhook_port or 5000}")
                print(f"📋 PID: {process.pid}")
                print(f"📄 Logs: {self.log_file}")
                return True
            else:
                print("❌ Server failed to start. Check logs.")
                return False
                
        except Exception as e:
            print(f"❌ Error starting server: {e}")
            return False
    
    def stop(self):
        """Stop the server"""
        print("🛑 Stopping Repository Server...")
        
        if not self.is_running():
            print("❌ Server is not running!")
            return False
        
        try:
            # Read PID
            with open(self.pid_file, 'r') as f:
                pid = int(f.read().strip())
            
            # Send SIGTERM
            os.kill(pid, signal.SIGTERM)
            
            # Wait for graceful shutdown
            for _ in range(10):
                if not self.is_running():
                    print("✅ Server stopped successfully!")
                    os.remove(self.pid_file)
                    return True
                time.sleep(1)
            
            # Force kill if still running
            os.kill(pid, signal.SIGKILL)
            print("⚠️  Server force stopped!")
            os.remove(self.pid_file)
            return True
            
        except Exception as e:
            print(f"❌ Error stopping server: {e}")
            return False
    
    def restart(self, **kwargs):
        """Restart the server"""
        print("🔄 Restarting Repository Server...")
        self.stop()
        time.sleep(2)
        return self.start(**kwargs)
    
    def status(self):
        """Check server status"""
        if self.is_running():
            print("✅ Server is running")
            try:
                with open(self.pid_file, 'r') as f:
                    pid = f.read().strip()
                print(f"📋 PID: {pid}")
            except:
                pass
            return True
        else:
            print("❌ Server is not running")
            return False
    
    def is_running(self):
        """Check if server is running"""
        try:
            if not os.path.exists(self.pid_file):
                return False
            
            with open(self.pid_file, 'r') as f:
                pid = int(f.read().strip())
            
            # Check if process exists
            os.kill(pid, 0)
            return True
        except:
            return False
    
    def logs(self, lines=50):
        """Show server logs"""
        if not os.path.exists(self.log_file):
            print("❌ No log file found")
            return
        
        print(f"📄 Last {lines} lines of server logs:")
        print("-" * 50)
        
        try:
            result = subprocess.run(
                ["tail", "-n", str(lines), self.log_file],
                capture_output=True,
                text=True
            )
            print(result.stdout)
        except:
            # Fallback for systems without tail
            with open(self.log_file, 'r') as f:
                all_lines = f.readlines()
                for line in all_lines[-lines:]:
                    print(line.rstrip())
    
    def test(self):
        """Run server tests"""
        print("🧪 Running server tests...")
        
        # Check if server is running
        if not self.is_running():
            print("❌ Server is not running. Start it first with: python manage.py start")
            return False
        
        # Run tests
        test_files = [
            "test_client.py",
            
        ]
        
        for test_file in test_files:
            if os.path.exists(test_file):
                print(f"Running {test_file}...")
                try:
                    result = subprocess.run([sys.executable, test_file], capture_output=True, text=True)
                    if result.returncode == 0:
                        print(f"✅ {test_file} passed")
                    else:
                        print(f"❌ {test_file} failed")
                        print(result.stderr)
                except Exception as e:
                    print(f"❌ Error running {test_file}: {e}")
        
        return True
    
    def clean(self):
        """Clean up temporary files"""
        print("🧹 Cleaning up temporary files...")
        
        files_to_remove = [
            self.pid_file,
            "*.pyc",
            "__pycache__",
            "*.log"
        ]
        
        for pattern in files_to_remove:
            if "*" in pattern:
                # Use glob for patterns
                import glob
                for file in glob.glob(pattern):
                    try:
                        os.remove(file)
                        print(f"Removed {file}")
                    except:
                        pass
            else:
                if os.path.exists(pattern):
                    try:
                        os.remove(pattern)
                        print(f"Removed {pattern}")
                    except:
                        pass
        
        print("✅ Cleanup completed")
    
    def config(self):
        """Show current configuration"""
        print("⚙️  Current Configuration:")
        print("-" * 30)
        
        try:
            settings = Settings.load(self.config_file)
            print(f"gRPC Host: {settings.server.host}")
            print(f"gRPC Port: {settings.server.port}")
            print(f"Max Workers: {settings.server.max_workers}")
            print(f"Watcher Period: {settings.watcher.period} seconds")
            print(f"Webhook Enabled: {settings.webhook.enabled}")
            print(f"Database: {settings.database.url}")
        except Exception as e:
            print(f"❌ Error loading config: {e}")
    
    def setup(self):
        """Setup the server environment"""
        print("🔧 Setting up Repository Server...")
        
        # Check Python version
        if sys.version_info < (3, 7):
            print("❌ Python 3.7+ required")
            return False
        
        # Check required files
        required_files = [
            "config.yaml",
            "unified_server.py",
            "src/server.py"
        ]
        
        for file in required_files:
            if not os.path.exists(file):
                print(f"❌ Required file missing: {file}")
                return False
        
        # Check if database exists, create if not
        if not os.path.exists("repos.db"):
            print("📊 Creating database...")
            try:
                from src.utils.db_utils import DatabaseManager
                from config.settings import Settings
                settings = Settings.load()
                db_manager = DatabaseManager(settings.database.url)
                print("✅ Database created")
            except Exception as e:
                print(f"❌ Error creating database: {e}")
                return False
        
        print("✅ Setup completed successfully!")
        return True

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Repository Server Manager')
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Start command
    start_parser = subparsers.add_parser('start', help='Start the server')
    start_parser.add_argument('--config', help='Configuration file')
    start_parser.add_argument('--host', help='gRPC server host')
    start_parser.add_argument('--port', type=int, help='gRPC server port')
    start_parser.add_argument('--webhook-port', type=int, help='HTTP webhook port')
    start_parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    # Stop command
    subparsers.add_parser('stop', help='Stop the server')
    
    # Restart command
    restart_parser = subparsers.add_parser('restart', help='Restart the server')
    restart_parser.add_argument('--config', help='Configuration file')
    restart_parser.add_argument('--host', help='gRPC server host')
    restart_parser.add_argument('--port', type=int, help='gRPC server port')
    restart_parser.add_argument('--webhook-port', type=int, help='HTTP webhook port')
    restart_parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    # Status command
    subparsers.add_parser('status', help='Check server status')
    
    # Logs command
    logs_parser = subparsers.add_parser('logs', help='Show server logs')
    logs_parser.add_argument('--lines', type=int, default=50, help='Number of lines to show')
    
    # Test command
    subparsers.add_parser('test', help='Run server tests')
    
    # Clean command
    subparsers.add_parser('clean', help='Clean up temporary files')
    
    # Config command
    subparsers.add_parser('config', help='Show current configuration')
    
    # Setup command
    subparsers.add_parser('setup', help='Setup the server environment')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    manager = ServerManager()
    
    if args.command == 'start':
        manager.start(
            config_file=args.config,
            host=args.host,
            port=args.port,
            webhook_port=args.webhook_port,
            debug=args.debug
        )
    elif args.command == 'stop':
        manager.stop()
    elif args.command == 'restart':
        manager.restart(
            config_file=args.config,
            host=args.host,
            port=args.port,
            webhook_port=args.webhook_port,
            debug=args.debug
        )
    elif args.command == 'status':
        manager.status()
    elif args.command == 'logs':
        manager.logs(args.lines)
    elif args.command == 'test':
        manager.test()
    elif args.command == 'clean':
        manager.clean()
    elif args.command == 'config':
        manager.config()
    elif args.command == 'setup':
        manager.setup()

if __name__ == "__main__":
    main()
