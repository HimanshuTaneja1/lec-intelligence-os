# DEPLOYMENT.md - Production Deployment Guide

## Pre-Deployment Checklist

- [ ] All API keys configured in `.env`
- [ ] JWT secret rotated and secured
- [ ] CORS origins whitelisted for production domain
- [ ] Database migration completed (if using)
- [ ] Tests passing (unit + integration)
- [ ] Security audit completed
- [ ] API documentation generated
- [ ] Monitoring configured
- [ ] Backup strategy implemented
- [ ] Rate limiting enabled

---

## Docker Deployment

### Building Images

```bash
# Build backend & frontend with docker-compose
docker-compose build

# Or build individual services
docker build -t lec-api:latest .
docker build -t lec-frontend:latest ./frontend
```

### Running Services

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f api
docker-compose logs -f frontend

# Stop services
docker-compose down
```

### Production Docker Compose

```yaml
version: "3.9"

services:
  api:
    image: lec-api:latest
    container_name: lec-api-prod
    restart: always
    ports:
      - "8000:8000"
    environment:
      - PORT=8000
      - LOG_LEVEL=WARNING
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - TAVILY_API_KEY=${TAVILY_API_KEY}
      - JWT_SECRET=${JWT_SECRET}
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    networks:
      - lec-network

  frontend:
    image: lec-frontend:latest
    container_name: lec-frontend-prod
    restart: always
    environment:
      - NEXT_PUBLIC_API_URL=https://api.yourdomain.com
    ports:
      - "3000:3000"
    depends_on:
      - api
    networks:
      - lec-network

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl/:/etc/nginx/ssl/
    depends_on:
      - api
      - frontend
    networks:
      - lec-network

networks:
  lec-network:
    driver: bridge
```

---

## Kubernetes Deployment

### Prerequisites
- `kubectl` configured
- Docker images pushed to registry
- Secrets configured in cluster

### Deployments

**Backend Deployment** (`backend-deployment.yaml`)
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lec-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: lec-api
  template:
    metadata:
      labels:
        app: lec-api
    spec:
      containers:
      - name: api
        image: registry.example.com/lec-api:latest
        ports:
        - containerPort: 8000
        env:
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: lec-secrets
              key: openai-api-key
        - name: JWT_SECRET
          valueFrom:
            secretKeyRef:
              name: lec-secrets
              key: jwt-secret
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: lec-api-service
spec:
  selector:
    app: lec-api
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
  type: LoadBalancer
```

### Deploy to Kubernetes
```bash
# Create namespace
kubectl create namespace lec

# Create secrets
kubectl create secret generic lec-secrets \
  --from-literal=openai-api-key=${OPENAI_API_KEY} \
  --from-literal=jwt-secret=${JWT_SECRET} \
  -n lec

# Deploy backend
kubectl apply -f backend-deployment.yaml -n lec

# Deploy frontend
kubectl apply -f frontend-deployment.yaml -n lec

# Check status
kubectl get pods -n lec
kubectl logs -n lec deployment/lec-api
```

---

## Cloud Platform Deployments

### AWS (ECS + EC2 / Fargate)

```bash
# Push images to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com

docker tag lec-api:latest <account>.dkr.ecr.us-east-1.amazonaws.com/lec-api:latest
docker push <account>.dkr.ecr.us-east-1.amazonaws.com/lec-api:latest

# Create ECS task definition (lec-api-task.json)
aws ecs register-task-definition --cli-input-json file://lec-api-task.json

# Create ECS service
aws ecs create-service \
  --cluster lec-cluster \
  --service-name lec-api \
  --task-definition lec-api:1 \
  --desired-count 2 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-xxx],securityGroups=[sg-xxx]}"
```

### Google Cloud (Cloud Run)

```bash
# Deploy backend
gcloud run deploy lec-api \
  --source . \
  --platform managed \
  --region us-central1 \
  --set-env-vars OPENAI_API_KEY=${OPENAI_API_KEY} \
  --memory 512Mi \
  --cpu 1 \
  --concurrency 100

# Deploy frontend
gcloud run deploy lec-frontend \
  --source ./frontend \
  --platform managed \
  --region us-central1 \
  --set-env-vars NEXT_PUBLIC_API_URL=https://lec-api-xxx.a.run.app
```

### Heroku

```bash
# Install Heroku CLI
heroku login

# Create Procfile in root
echo "web: uvicorn api.main:app --host 0.0.0.0 --port \$PORT" > Procfile

# Deploy
git push heroku main

# View logs
heroku logs --tail
```

---

## Reverse Proxy (Nginx)

**Production `nginx.conf`:**
```nginx
upstream api {
    server api:8000;
}

upstream frontend {
    server frontend:3000;
}

server {
    listen 80;
    server_name api.yourdomain.com;
    
    location / {
        proxy_pass http://api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # For streaming responses
        proxy_buffering off;
        proxy_cache off;
        proxy_redirect off;
    }
}

server {
    listen 80;
    server_name yourdomain.com;
    
    location / {
        proxy_pass http://frontend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
    
    location /api {
        proxy_pass http://api;
        proxy_set_header Host $host;
    }
}
```

---

## SSL/TLS Configuration

### Let's Encrypt with Certbot

```bash
# Install certbot
sudo apt-get install certbot python3-certbot-nginx

# Get certificate
sudo certbot certonly --standalone -d yourdomain.com -d api.yourdomain.com

# Auto-renew
sudo systemctl enable certbot.timer
sudo systemctl start certbot.timer
```

### Update Nginx for HTTPS
```nginx
server {
    listen 443 ssl http2;
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    
    # Redirect HTTP to HTTPS
    if ($scheme != "https") {
        return 301 https://$server_name$request_uri;
    }
}
```

---

## Environment-Specific Configuration

### Development (`.env`)
```bash
LOG_LEVEL=DEBUG
CORS_ORIGINS=http://localhost:3000
JWT_SECRET=dev-secret-key
MAX_BUDGET_USD=999999  # Unlimited for testing
```

### Staging (`.env.staging`)
```bash
LOG_LEVEL=INFO
CORS_ORIGINS=https://staging.yourdomain.com
JWT_SECRET=${STAGING_JWT_SECRET}
MAX_BUDGET_USD=500.00
```

### Production (`.env.production`)
```bash
LOG_LEVEL=WARNING
CORS_ORIGINS=https://yourdomain.com,https://api.yourdomain.com
JWT_SECRET=${PRODUCTION_JWT_SECRET}
MAX_BUDGET_USD=1000.00
OPENAI_API_KEY=${PRODUCTION_OPENAI_KEY}
```

---

## Database Migration (If Using)

```bash
# Create tables
alembic upgrade head

# Backup before migration
pg_dump lec_db > backup_$(date +%Y%m%d).sql

# Run migrations
alembic upgrade head

# Verify
psql lec_db -c "SELECT version_num FROM alembic_version;"
```

---

## Monitoring & Logging

### Application Monitoring
```python
# In api/main.py
import logging
from pythonjsonlogger import jsonlogger

# JSON structured logging for ELK/CloudWatch
logHandler = logging.FileHandler('logs/app.log')
formatter = jsonlogger.JsonFormatter()
logHandler.setFormatter(formatter)
logger.addHandler(logHandler)
```

### Health Checks
```bash
# Kubernetes liveness probe
curl http://localhost:8000/health/ready

# CloudWatch custom metric
aws cloudwatch put-metric-data \
  --namespace LEC \
  --metric-name APIHealthy \
  --value 1
```

### Cost Monitoring
```python
# Track OpenAI API costs
# Already implemented in agent/cost_tracker.py
# Export to CloudWatch/Datadog:

import json
logs = {
    "service": "lec-api",
    "timestamp": datetime.now().isoformat(),
    "openai_cost_usd": 0.00245,
    "tokens": 370,
    "duration_ms": 1234
}
print(json.dumps(logs))  # Logs service will parse & aggregate
```

---

## Scaling Strategy

### Vertical Scaling (Single Instance)
```bash
# Increase container resources
# In docker-compose.yml
deploy:
  resources:
    limits:
      cpus: '2'
      memory: 2G
    reservations:
      cpus: '1'
      memory: 1G
```

### Horizontal Scaling (Multiple Instances)
```bash
# Docker Swarm
docker swarm init
docker stack deploy -c docker-compose.yml lec

# Scale service
docker service scale lec_api=5

# Or with docker-compose (single machine)
docker-compose up --scale api=3
```

### Load Balancing
```nginx
upstream api_backends {
    server api-1:8000;
    server api-2:8000;
    server api-3:8000;
    keepalive 32;
}

server {
    location / {
        proxy_pass http://api_backends;
    }
}
```

---

## Disaster Recovery

### Backup Strategy
```bash
# Daily backup of conversation logs
0 2 * * * docker exec lec-api tar czf /backups/conversation-$(date +\%Y\%m\%d).tar.gz /app/data

# Offsite backup to S3
aws s3 cp /backups/ s3://lec-backups/$(date +%Y-%m-%d)/ --recursive

# Retention: Keep 30 days
aws s3api delete-object --bucket lec-backups --key old-backup.tar.gz
```

### Restore Procedure
```bash
# List available backups
aws s3 ls s3://lec-backups/

# Download and restore
aws s3 cp s3://lec-backups/2026-04-23/conversation-20260423.tar.gz .
tar xzf conversation-20260423.tar.gz -C /app/data

# Verify
curl http://localhost:8000/health
```

---

## Security Hardening

### Network Security
```bash
# Firewall rules
- Allow: Frontend ports 80/443 to public
- Allow: API port 8000 only from frontend/load balancer
- Deny: All other inbound
- Allow: Outbound to OpenAI, Tavily APIs
```

### Secrets Management
```bash
# Use AWS Secrets Manager / HashiCorp Vault
aws secretsmanager create-secret --name lec/jwt-secret --secret-string "$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"

# Rotate secrets monthly
aws secretsmanager rotate-secret --secret-id lec/jwt-secret --rotation-rules AutomaticallyAfterDays=30
```

### API Security
```bash
# Rate limiting (via Nginx)
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;
location /api/ {
    limit_req zone=api_limit burst=20;
}

# CORS headers
add_header Access-Control-Allow-Origin "https://yourdomain.com";

# Security headers
add_header X-Content-Type-Options "nosniff";
add_header X-Frame-Options "DENY";
add_header X-XSS-Protection "1; mode=block";
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains";
```

---

## Post-Deployment Validation

```bash
#!/bin/bash

echo "🔍 Validating Production Deployment..."

# Health check
echo "1. Health endpoint..."
curl -f http://api.yourdomain.com/health || exit 1

# API docs
echo "2. API documentation..."
curl -f http://api.yourdomain.com/docs || exit 1

# Login endpoint
echo "3. Authentication..."
curl -f -X POST http://api.yourdomain.com/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"lec2024"}' || exit 1

# Chat endpoint (with token)
echo "4. Chat functionality..."
TOKEN=$(curl -s -X POST http://api.yourdomain.com/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"lec2024"}' | jq -r .access_token)

curl -f -X POST http://api.yourdomain.com/agent/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"Hello","stream":false}' || exit 1

echo "✅ All validation checks passed!"
```

---

**Last Updated**: April 2026  
**Version**: 1.0
