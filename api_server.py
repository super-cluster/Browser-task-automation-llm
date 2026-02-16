"""
FastAPI Server for Browser Automation API
Production-ready REST API with Celery task queue
"""

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import redis
import logging
from datetime import datetime

from config import settings
from models import (
    TaskRequest, TaskResponse, TaskStatusResponse,
    TaskResult, TaskListResponse, HealthResponse, ErrorResponse,
    TaskStatus as TaskStatusEnum
)
from celery_app import (
    celery_app, run_browser_automation,
    get_task_status, cancel_task
)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Redis client for health checks
redis_client = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for startup/shutdown"""
    global redis_client
    
    # Startup
    logger.info("Starting Browser Automation API...")
    try:
        redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD,
            decode_responses=True
        )
        redis_client.ping()
        logger.info("✅ Connected to Redis")
    except Exception as e:
        logger.error(f"❌ Failed to connect to Redis: {e}")
        redis_client = None
    
    yield
    
    # Shutdown
    logger.info("Shutting down Browser Automation API...")
    if redis_client:
        redis_client.close()


# Create FastAPI app
app = FastAPI(
    title=settings.API_TITLE,
    version=settings.API_VERSION,
    description="Production-ready browser automation API with Celery task queue",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)}
    )


# API Endpoints

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information"""
    return {
        "name": settings.API_TITLE,
        "version": settings.API_VERSION,
        "status": "running",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    Health check endpoint
    
    Returns API status, Redis connection, and active workers
    """
    # Check Redis connection
    redis_connected = False
    if redis_client:
        try:
            redis_client.ping()
            redis_connected = True
        except:
            pass
    
    # Check active workers
    workers_active = 0
    try:
        inspect = celery_app.control.inspect()
        active_workers = inspect.active()
        if active_workers:
            workers_active = len(active_workers)
    except:
        pass
    
    return HealthResponse(
        status="healthy" if redis_connected else "degraded",
        redis_connected=redis_connected,
        workers_active=workers_active
    )


@app.post(
    "/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Tasks"]
)
async def create_task(request: TaskRequest):
    """
    Create a new browser automation task
    
    The task will be queued and processed asynchronously by Celery workers.
    Returns a job ID that can be used to check status and retrieve results.
    
    - **task**: Natural language description of what to automate
    - **priority**: Task priority (0-9, higher = more urgent)
    - **timeout**: Maximum execution time in seconds
    """
    try:
        # Queue task to Celery
        result = run_browser_automation.apply_async(
            args=[request.task],
            priority=request.priority,
            time_limit=request.timeout
        )
        
        logger.info(f"Created task {result.id}: {request.task[:50]}...")
        
        return TaskResponse(
            job_id=result.id,
            status=TaskStatusEnum.PENDING,
            created_at=datetime.utcnow(),
            status_url=f"/tasks/{result.id}"
        )
        
    except Exception as e:
        logger.error(f"Failed to create task: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to queue task: {str(e)}"
        )


@app.get("/tasks/{job_id}", response_model=TaskStatusResponse, tags=["Tasks"])
async def get_task_status_endpoint(job_id: str):
    """
    Get status of a specific task
    
    Returns current status, progress information, and metadata.
    
    Possible statuses:
    - **PENDING**: Task is queued
    - **RUNNING**: Task is being executed
    - **SUCCESS**: Task completed successfully
    - **FAILURE**: Task failed
    - **CANCELLED**: Task was cancelled
    """
    try:
        status_info = get_task_status(job_id)
        return TaskStatusResponse(**status_info)
    except Exception as e:
        logger.error(f"Failed to get task status: {e}")
        raise HTTPException(
            status_code=404,
            detail=f"Task not found: {job_id}"
        )


@app.get("/tasks/{job_id}/result", response_model=TaskResult, tags=["Tasks"])
async def get_task_result(job_id: str):
    """
    Get result of a completed task
    
    Returns the full result including any data extracted by the automation.
    Only available for completed tasks (SUCCESS or FAILURE status).
    """
    try:
        from celery.result import AsyncResult
        
        result = AsyncResult(job_id, app=celery_app)
        
        if result.state == 'PENDING':
            raise HTTPException(
                status_code=202,
                detail="Task is still pending"
            )
        elif result.state == 'RUNNING':
            raise HTTPException(
                status_code=202,
                detail="Task is still running"
            )
        elif result.state == 'SUCCESS':
            return TaskResult(
                job_id=job_id,
                status=TaskStatusEnum.SUCCESS,
                result=result.result
            )
        elif result.state == 'FAILURE':
            return TaskResult(
                job_id=job_id,
                status=TaskStatusEnum.FAILURE,
                error=str(result.info)
            )
        else:
            raise HTTPException(
                status_code=404,
                detail=f"Task not found: {job_id}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get task result: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve result: {str(e)}"
        )


@app.delete("/tasks/{job_id}", tags=["Tasks"])
async def cancel_task_endpoint(job_id: str):
    """
    Cancel a running task
    
    Terminates the task execution and marks it as cancelled.
    Only works for tasks that are currently running.
    """
    try:
        success = cancel_task(job_id)
        if success:
            return {"job_id": job_id, "status": "cancelled"}
        else:
            raise HTTPException(
                status_code=400,
                detail="Failed to cancel task"
            )
    except Exception as e:
        logger.error(f"Failed to cancel task: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to cancel task: {str(e)}"
        )


@app.get("/tasks", response_model=TaskListResponse, tags=["Tasks"])
async def list_tasks(
    status: str = None,
    limit: int = 10,
    offset: int = 0
):
    """
    List all tasks
    
    Returns a paginated list of tasks, optionally filtered by status.
    
    - **status**: Filter by task status (PENDING, RUNNING, SUCCESS, FAILURE)
    - **limit**: Maximum number of tasks to return
    - **offset**: Number of tasks to skip (for pagination)
    """
    try:
        # Get all task IDs from Celery
        # Note: This is a simplified implementation
        # In production, you'd want to store task metadata in Redis/DB
        
        inspect = celery_app.control.inspect()
        
        tasks = []
        
        # Get active tasks
        active = inspect.active()
        if active:
            for worker, task_list in active.items():
                for task in task_list:
                    if not status or status.upper() == 'RUNNING':
                        tasks.append(TaskStatusResponse(
                            job_id=task['id'],
                            status=TaskStatusEnum.RUNNING
                        ))
        
        # Get reserved tasks (queued)
        reserved = inspect.reserved()
        if reserved:
            for worker, task_list in reserved.items():
                for task in task_list:
                    if not status or status.upper() == 'PENDING':
                        tasks.append(TaskStatusResponse(
                            job_id=task['id'],
                            status=TaskStatusEnum.PENDING
                        ))
        
        # Apply pagination
        total = len(tasks)
        tasks = tasks[offset:offset + limit]
        
        return TaskListResponse(total=total, tasks=tasks)
        
    except Exception as e:
        logger.error(f"Failed to list tasks: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list tasks: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "api_server:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=True,
        log_level="info"
    )
