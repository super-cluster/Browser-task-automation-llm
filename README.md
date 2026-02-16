# Browser Automation API

Production-ready REST API for browser automation using FastAPI, Redis, and Celery.

## Features

✅ **Non-blocking** - Tasks run in background, instant API response  
✅ **Scalable** - Add workers to handle more concurrent tasks  
✅ **Monitored** - Flower dashboard for real-time monitoring  
✅ **Production-ready** - Docker deployment with health checks  
✅ **Type-safe** - Pydantic validation for all requests/responses  

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Start Services with Docker

```bash
docker-compose up
```

This starts:
- **Redis** (port 6379) - Message broker
- **FastAPI** (port 8000) - REST API
- **Celery Workers** (2 instances) - Task processors
- **Flower** (port 5555) - Monitoring dashboard

### 3. Test the API

```bash
# Create a task
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"task": "Search Google for Playwright"}'

# Check status
curl http://localhost:8000/tasks/{job_id}

# Get result
curl http://localhost:8000/tasks/{job_id}/result
```

Or use the Python client:

```bash
python test_api_client.py
```

## Documentation

- **API Guide**: [API_GUIDE.md](API_GUIDE.md) - Complete API reference
- **API Docs**: http://localhost:8000/docs - Interactive Swagger UI
- **Flower Dashboard**: http://localhost:5555 - Task monitoring

## Architecture

```
Client → FastAPI → Redis Queue → Celery Workers → Browser Automation
         ↓                              ↓
      Job ID                        Result Storage
```

## Project Structure

```
automate-browser/
├── api_server.py          # FastAPI server
├── celery_app.py          # Celery tasks
├── config.py              # Configuration
├── models.py              # Pydantic models
├── production_agent.py    # Browser automation agent
├── interactive_extractor.py  # Element extraction
├── docker-compose.yml     # Docker services
├── Dockerfile             # Container image
├── requirements.txt       # Python dependencies
└── API_GUIDE.md          # API documentation
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/tasks` | Create automation task |
| GET | `/tasks/{job_id}` | Get task status |
| GET | `/tasks/{job_id}/result` | Get task result |
| DELETE | `/tasks/{job_id}` | Cancel task |
| GET | `/tasks` | List all tasks |
| GET | `/health` | Health check |

## Configuration

Copy `.env.example` to `.env` and customize:

```bash
cp .env.example .env
```

Key settings:
- `REDIS_HOST` - Redis server host
- `CELERY_TASK_TIME_LIMIT` - Max task duration
- `MAX_STEPS` - Max automation steps
- `MODEL_NAME` - LLM model to use

## Scaling

Add more workers for higher throughput:

```bash
docker-compose up --scale worker=5
```

Performance:
- 1 worker: ~2-3 tasks/minute
- 5 workers: ~10-15 tasks/minute
- 10 workers: ~20-30 tasks/minute

## Monitoring

### Flower Dashboard
Visit http://localhost:5555 for:
- Active tasks
- Worker status
- Task history
- Performance metrics

### Logs
```bash
# All logs
docker-compose logs -f

# API only
docker-compose logs -f api

# Workers only
docker-compose logs -f worker
```

## Development

### Run Locally (without Docker)

```bash
# Terminal 1: Start Redis
redis-server

# Terminal 2: Start API
uvicorn api_server:app --reload

# Terminal 3: Start Worker
celery -A celery_app worker --loglevel=info

# Terminal 4: Start Flower (optional)
celery -A celery_app flower
```

### Run Tests

```bash
python test_api_client.py
```

## Troubleshooting

**Redis connection failed**:
```bash
docker-compose restart redis
```

**No workers active**:
```bash
docker-compose logs worker
docker-compose restart worker
```

**Task stuck in PENDING**:
- Check workers are running: `docker-compose ps`
- Check Flower dashboard: http://localhost:5555
- View worker logs: `docker-compose logs worker`

## License

MIT

## Contributing

Contributions welcome! Please open an issue or PR.
