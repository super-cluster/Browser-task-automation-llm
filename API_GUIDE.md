# Browser Automation API - Quick Start Guide

Production-ready REST API for browser automation using FastAPI, Redis, and Celery.

## Quick Start

### 1. Start the Services

```bash
# Using Docker Compose (recommended)
docker-compose up

# Or manually (requires Redis running)
# Terminal 1: Start Redis
redis-server

# Terminal 2: Start API server
uvicorn api_server:app --reload

# Terminal 3: Start Celery worker
celery -A celery_app worker --loglevel=info

# Terminal 4: Start Flower (optional monitoring)
celery -A celery_app flower
```

### 2. Access the Services

- **API Documentation**: http://localhost:8000/docs
- **API Server**: http://localhost:8000
- **Flower Dashboard**: http://localhost:5555

## API Endpoints

### Create Task
```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "task": "Search Google for Playwright Python version",
    "priority": 5,
    "timeout": 300
  }'

# Response:
{
  "job_id": "abc-123-def-456",
  "status": "PENDING",
  "created_at": "2024-02-15T10:30:00Z",
  "status_url": "/tasks/abc-123-def-456"
}
```

### Check Status
```bash
curl http://localhost:8000/tasks/abc-123-def-456

# Response:
{
  "job_id": "abc-123-def-456",
  "status": "RUNNING",
  "current_step": 5,
  "total_steps": 15,
  "progress_message": "Clicking search button"
}
```

### Get Result
```bash
curl http://localhost:8000/tasks/abc-123-def-456/result

# Response:
{
  "job_id": "abc-123-def-456",
  "status": "SUCCESS",
  "result": {
    "summary": "Latest Playwright version is 1.40.0"
  },
  "duration": 28.5
}
```

### Cancel Task
```bash
curl -X DELETE http://localhost:8000/tasks/abc-123-def-456
```

### List Tasks
```bash
curl http://localhost:8000/tasks?status=RUNNING&limit=10
```

### Health Check
```bash
curl http://localhost:8000/health

# Response:
{
  "status": "healthy",
  "redis_connected": true,
  "workers_active": 2
}
```

## Task Statuses

- **PENDING**: Task is queued, waiting for worker
- **RUNNING**: Task is being executed
- **SUCCESS**: Task completed successfully
- **FAILURE**: Task failed with error
- **CANCELLED**: Task was cancelled by user

## Configuration

Edit `.env` file or set environment variables:

```bash
# API Settings
API_HOST=0.0.0.0
API_PORT=8000

# Redis Settings
REDIS_HOST=localhost
REDIS_PORT=6379

# Celery Settings
CELERY_TASK_TIME_LIMIT=600  # 10 minutes

# Browser Settings
MAX_STEPS=30
HEADLESS=false

# LLM Settings
OPENAI_BASE_URL=https://ollama.com/v1
MODEL_NAME=gpt-oss:120b
```

## Monitoring

### Flower Dashboard

Visit http://localhost:5555 to see:
- Active tasks
- Worker status
- Task history
- Success/failure rates
- Real-time graphs

### API Logs

```bash
# View API logs
docker-compose logs -f api

# View worker logs
docker-compose logs -f worker

# View all logs
docker-compose logs -f
```

## Scaling

### Add More Workers

```bash
# Docker Compose
docker-compose up --scale worker=5

# Manual
celery -A celery_app worker --hostname=worker2
celery -A celery_app worker --hostname=worker3
```

### Performance

- **1 worker**: ~2-3 tasks/minute
- **5 workers**: ~10-15 tasks/minute
- **10 workers**: ~20-30 tasks/minute

## Example: Python Client

```python
import requests
import time

# Create task
response = requests.post(
    "http://localhost:8000/tasks",
    json={
        "task": "Search Google for Playwright",
        "priority": 5
    }
)
job_id = response.json()["job_id"]
print(f"Created task: {job_id}")

# Poll for result
while True:
    status = requests.get(f"http://localhost:8000/tasks/{job_id}")
    data = status.json()
    
    if data["status"] == "SUCCESS":
        result = requests.get(f"http://localhost:8000/tasks/{job_id}/result")
        print("Result:", result.json())
        break
    elif data["status"] == "FAILURE":
        print("Task failed:", data.get("error"))
        break
    
    print(f"Status: {data['status']} - Step {data.get('current_step', 0)}")
    time.sleep(2)
```

## Troubleshooting

### Redis Connection Failed
```bash
# Check Redis is running
docker-compose ps redis

# Restart Redis
docker-compose restart redis
```

### No Workers Active
```bash
# Check worker logs
docker-compose logs worker

# Restart workers
docker-compose restart worker
```

### Task Stuck in PENDING
- Check if workers are running
- Check Redis connection
- View Flower dashboard for queue status

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for:
- Production configuration
- Security best practices
- Load balancing
- Monitoring setup
- Backup strategies
