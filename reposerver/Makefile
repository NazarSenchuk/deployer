# Repository Server Makefile

.PHONY: help start stop restart status test clean setup install

help:  ## Show this help message
	@echo "Repository Server Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  [36m%-15s[0m %s\n", $$1, $$2}'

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
