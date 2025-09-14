#!/usr/bin/env python3
"""
Project Restructuring Script
Reorganizes the project structure for better maintainability
"""

import os
import shutil
from pathlib import Path

def restructure_project():
    """Reorganize the project structure"""
    print("🏗️  Restructuring Repository Server Project...")
    
    # Create new directory structure
    directories = [
        "bin/",           # Executable scripts
        "tests/",         # All test files
        "scripts/",       # Utility scripts
        "docs/",          # Documentation
        "logs/",          # Log files
        "data/",          # Data files
        "backup/",        # Backup files
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"✅ Created directory: {directory}")
    
    # Move test files to tests directory
    test_files = [
        "test_production_webhook.py",
        "test_simple_watcher_webhook.py", 
        "test_watcher_webhook.py",
        "test_webhook_simple.py",
        "test_client.py"
    ]
    
    for test_file in test_files:
        if os.path.exists(test_file):
            shutil.move(test_file, f"tests/{test_file}")
            print(f"✅ Moved {test_file} to tests/")
    
    # Move management scripts to bin directory
    bin_files = [
        "unified_server.py",
        "manage.py",
        "production_webhook_gateway.py",
        "simple_webhook_handler.py"
    ]
    
    for bin_file in bin_files:
        if os.path.exists(bin_file):
            shutil.move(bin_file, f"bin/{bin_file}")
            print(f"✅ Moved {bin_file} to bin/")
    
    # Move documentation to docs directory
    doc_files = [
        "PRODUCTION_WEBHOOK_RECOMMENDATIONS.md"
    ]
    
    for doc_file in doc_files:
        if os.path.exists(doc_file):
            shutil.move(doc_file, f"docs/{doc_file}")
            print(f"✅ Moved {doc_file} to docs/")
    
    # Move log files to logs directory
    log_files = [
        "repo_server.log"
    ]
    
    for log_file in log_files:
        if os.path.exists(log_file):
            shutil.move(log_file, f"logs/{log_file}")
            print(f"✅ Moved {log_file} to logs/")
    
    # Move data files to data directory
    data_files = [
        "repos.db"
    ]
    
    for data_file in data_files:
        if os.path.exists(data_file):
            shutil.move(data_file, f"data/{data_file}")
            print(f"✅ Moved {data_file} to data/")
    
    # Create symlinks for backward compatibility
    symlinks = {
        "unified_server.py": "bin/unified_server.py",
        "manage.py": "bin/manage.py",
        "repo_server.log": "logs/repo_server.log",
        "repos.db": "data/repos.db"
    }
    
    for link_name, target in symlinks.items():
        if os.path.exists(target) and not os.path.exists(link_name):
            os.symlink(target, link_name)
            print(f"✅ Created symlink: {link_name} -> {target}")
    
    # Update config.yaml to use new paths
    update_config_paths()
    
    print("\n🎉 Project restructuring completed!")
    print("\n📁 New Structure:")
    print("├── bin/                    # Executable scripts")
    print("├── src/                    # Source code")
    print("├── tests/                  # Test files")
    print("├── scripts/                # Utility scripts")
    print("├── docs/                   # Documentation")
    print("├── logs/                   # Log files")
    print("├── data/                   # Data files")
    print("├── config.yaml             # Configuration")
    print("└── requirements.txt        # Dependencies")

def update_config_paths():
    """Update configuration file paths"""
    config_file = "config.yaml"
    if not os.path.exists(config_file):
        return
    
    print("📝 Updating configuration paths...")
    
    # Read current config
    with open(config_file, 'r') as f:
        content = f.read()
    
    # Update paths
    content = content.replace("repos.db", "data/repos.db")
    content = content.replace("repo_server.log", "logs/repo_server.log")
    
    # Write updated config
    with open(config_file, 'w') as f:
        f.write(content)
    
    print("✅ Configuration paths updated")

def create_makefile():
    """Create a Makefile for common operations"""
    makefile_content = """# Repository Server Makefile

.PHONY: help start stop restart status test clean setup install

help:  ## Show this help message
	@echo "Repository Server Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\\n", $$1, $$2}'

install:  ## Install dependencies
	pip install -r requirements.txt

setup:  ## Setup the server environment
	python bin/manage.py setup

start:  ## Start the server
	python bin/manage.py start

stop:  ## Stop the server
	python bin/manage.py stop

restart:  ## Restart the server
	python bin/manage.py restart

status:  ## Check server status
	python bin/manage.py status

logs:  ## Show server logs
	python bin/manage.py logs

test:  ## Run tests
	python bin/manage.py test

clean:  ## Clean up temporary files
	python bin/manage.py clean

dev:  ## Start in development mode
	python bin/manage.py start --debug

prod:  ## Start in production mode
	python bin/manage.py start --host 0.0.0.0 --port 50051

webhook-test:  ## Test webhook functionality
	python tests/test_production_webhook.py

watcher-test:  ## Test watcher functionality
	python tests/test_simple_watcher_webhook.py

all-tests:  ## Run all tests
	python bin/manage.py test
	python tests/test_production_webhook.py
	python tests/test_simple_watcher_webhook.py
"""
    
    with open("Makefile", 'w') as f:
        f.write(makefile_content)
    
    print("✅ Created Makefile")

def create_docker_files():
    """Create Docker configuration files"""
    
    # Dockerfile
    dockerfile_content = """FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \\
    git \\
    libgit2-dev \\
    pkg-config \\
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY . .

# Create necessary directories
RUN mkdir -p logs data

# Expose ports
EXPOSE 50051 5000

# Start the server
CMD ["python", "bin/unified_server.py"]
"""
    
    with open("Dockerfile", 'w') as f:
        f.write(dockerfile_content)
    
    # docker-compose.yml
    compose_content = """version: '3.8'

services:
  repo-server:
    build: .
    ports:
      - "50051:50051"  # gRPC server
      - "5000:5000"    # HTTP webhook gateway
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
      - ./config.yaml:/app/config.yaml
    environment:
      - PYTHONPATH=/app/src
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
"""
    
    with open("docker-compose.yml", 'w') as f:
        f.write(compose_content)
    
    print("✅ Created Docker configuration files")

def main():
    """Main function"""
    print("🚀 Repository Server Project Restructuring")
    print("=" * 50)
    
    # Restructure project
    restructure_project()
    
    # Create additional files
    create_makefile()
    create_docker_files()
    
    print("\n🎉 Project restructuring completed successfully!")
    print("\n📋 Next steps:")
    print("1. Run: make setup")
    print("2. Run: make start")
    print("3. Run: make test")
    print("\n💡 Use 'make help' to see all available commands")

if __name__ == "__main__":
    main()
