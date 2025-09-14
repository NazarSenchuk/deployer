# Production Webhook System Recommendations

## 🚨 Current Issues

### Security Issues
- ❌ Broken signature validation (missing sha256= prefix handling)
- ❌ No rate limiting or DDoS protection
- ❌ No input validation for payload size
- ❌ No IP whitelisting for GitHub webhooks

### Architecture Issues
- ❌ Repository lookup by name is missing
- ❌ No webhook registration system
- ❌ Mixed HTTP and gRPC responsibilities
- ❌ No webhook persistence in database

### Error Handling
- ❌ Silent failures in signature validation
- ❌ No retry mechanism for failed webhooks
- ❌ No webhook delivery status tracking

## 🎯 Recommended Production Architecture

### 1. Separate Webhook Service
```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   GitHub        │───▶│  Webhook Gateway │───▶│  gRPC Server    │
│   (Webhook)     │    │  (HTTP Server)   │    │  (Repository)   │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

### 2. Database Schema Updates
```sql
-- Webhook configurations
CREATE TABLE webhook_configs (
    id VARCHAR(36) PRIMARY KEY,
    repo_id VARCHAR(36) NOT NULL,
    provider VARCHAR(50) NOT NULL,  -- github, gitlab, etc.
    webhook_url VARCHAR(500) NOT NULL,
    secret VARCHAR(255) NOT NULL,
    events JSON NOT NULL,           -- ["push", "pull_request"]
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (repo_id) REFERENCES repositories(repo_id)
);

-- Webhook delivery logs
CREATE TABLE webhook_deliveries (
    id VARCHAR(36) PRIMARY KEY,
    webhook_id VARCHAR(36) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    payload JSON NOT NULL,
    signature VARCHAR(255),
    status VARCHAR(20) NOT NULL,    -- pending, success, failed
    response_code INTEGER,
    response_body TEXT,
    attempts INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP,
    FOREIGN KEY (webhook_id) REFERENCES webhook_configs(id)
);
```

### 3. Repository Lookup System
```python
def find_repository_by_github_name(github_repo_name: str) -> Optional[str]:
    """Find repository ID by GitHub repository name"""
    # Query: SELECT repo_id FROM repositories WHERE repo_url LIKE '%github.com/owner/repo%'
    pass
```

### 4. Security Enhancements
```python
# Rate limiting
from collections import defaultdict
import time

class RateLimiter:
    def __init__(self, max_requests=100, window_seconds=60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)
    
    def is_allowed(self, ip: str) -> bool:
        now = time.time()
        # Clean old requests
        self.requests[ip] = [req_time for req_time in self.requests[ip] 
                           if now - req_time < self.window_seconds]
        
        # Check if under limit
        return len(self.requests[ip]) < self.max_requests

# IP whitelisting
GITHUB_IPS = [
    "140.82.112.0/20",
    "185.199.108.0/22",
    "192.30.252.0/22"
]

def is_github_ip(ip: str) -> bool:
    """Check if IP is from GitHub"""
    import ipaddress
    for cidr in GITHUB_IPS:
        if ipaddress.ip_address(ip) in ipaddress.ip_network(cidr):
            return True
    return False
```

### 5. Proper Signature Validation
```python
def validate_github_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Validate GitHub webhook signature"""
    if not signature.startswith('sha256='):
        return False
    
    expected_signature = hmac.new(
        secret.encode('utf-8'),
        payload,
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(signature[7:], expected_signature)
```

### 6. Webhook Registration System
```python
class WebhookManager:
    def register_github_webhook(self, repo_id: str, webhook_url: str) -> str:
        """Register webhook with GitHub"""
        # Use GitHub API to create webhook
        pass
    
    def unregister_webhook(self, webhook_id: str) -> bool:
        """Unregister webhook from GitHub"""
        pass
```

### 7. Monitoring & Metrics
```python
class WebhookMetrics:
    def record_delivery(self, webhook_id: str, status: str, duration: float):
        """Record webhook delivery metrics"""
        pass
    
    def get_webhook_stats(self, webhook_id: str) -> dict:
        """Get webhook statistics"""
        pass
```

## 🚀 Implementation Priority

### Phase 1: Critical Fixes (Week 1)
1. ✅ Fix signature validation
2. ✅ Add repository lookup by name
3. ✅ Add proper error handling
4. ✅ Add rate limiting

### Phase 2: Architecture (Week 2)
1. ✅ Separate webhook gateway service
2. ✅ Add webhook database tables
3. ✅ Implement webhook registration
4. ✅ Add monitoring

### Phase 3: Production Features (Week 3)
1. ✅ Add retry mechanism
2. ✅ Add webhook delivery tracking
3. ✅ Add comprehensive logging
4. ✅ Add health checks

## 🔧 Quick Fixes for Current System

### 1. Fix Signature Validation
```python
def _validate_signature(self, payload: str, signature: str) -> bool:
    """Validate webhook signature using HMAC"""
    if not signature.startswith('sha256='):
        return False
    
    expected_signature = hmac.new(
        self.settings.webhook.secret.encode('utf-8'),
        payload.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(signature[7:], expected_signature)
```

### 2. Add Repository Lookup
```python
def find_repository_by_github_name(self, github_repo_name: str) -> Optional[str]:
    """Find repository ID by GitHub repository name"""
    session = self.db_manager.Session()
    try:
        repo = session.query(Repository).filter(
            Repository.repo_url.like(f'%github.com/{github_repo_name}%')
        ).first()
        return repo.repo_id if repo else None
    finally:
        session.close()
```

### 3. Add Rate Limiting
```python
from collections import defaultdict
import time

class SimpleRateLimiter:
    def __init__(self, max_requests=100, window_seconds=60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)
    
    def is_allowed(self, ip: str) -> bool:
        now = time.time()
        self.requests[ip] = [req_time for req_time in self.requests[ip] 
                           if now - req_time < self.window_seconds]
        return len(self.requests[ip]) < self.max_requests
```

## 📊 Production Checklist

- [ ] Fix signature validation
- [ ] Add repository lookup by name
- [ ] Add rate limiting
- [ ] Add IP whitelisting
- [ ] Add webhook database tables
- [ ] Add webhook registration system
- [ ] Add monitoring and metrics
- [ ] Add retry mechanism
- [ ] Add comprehensive logging
- [ ] Add health checks
- [ ] Add webhook delivery tracking
- [ ] Add error alerting
- [ ] Add performance monitoring
