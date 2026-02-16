"""
Pydantic models for API request/response validation
"""

from pydantic import BaseModel, Field
from typing import Optional, Any, Dict
from datetime import datetime
from enum import Enum


class TaskStatus(str, Enum):
    """Task status enumeration"""
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    CANCELLED = "CANCELLED"


class TaskRequest(BaseModel):
    """Request model for creating a new automation task"""
    task: str = Field(
        ..., 
        description="Natural language description of the automation task",
        min_length=1,
        max_length=1000,
        examples=["Search Google for Playwright Python version"]
    )
    priority: int = Field(
        default=5,
        description="Task priority (0-9, higher = more urgent)",
        ge=0,
        le=9
    )
    timeout: int = Field(
        default=300,
        description="Maximum execution time in seconds",
        ge=10,
        le=600
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "task": "Go to booking.com and search for hotels in Tokyo, Japan",
                "priority": 5,
                "timeout": 300
            }
        }


class TaskResponse(BaseModel):
    """Response model for task creation"""
    job_id: str = Field(..., description="Unique job identifier")
    status: TaskStatus = Field(..., description="Current task status")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status_url: str = Field(..., description="URL to check task status")
    
    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "abc-123-def-456",
                "status": "PENDING",
                "created_at": "2024-02-15T10:30:00Z",
                "status_url": "/tasks/abc-123-def-456"
            }
        }


class TaskStatusResponse(BaseModel):
    """Response model for task status check"""
    job_id: str
    status: TaskStatus
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    current_step: Optional[int] = None
    total_steps: Optional[int] = None
    progress_message: Optional[str] = None
    error: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "abc-123-def-456",
                "status": "RUNNING",
                "created_at": "2024-02-15T10:30:00Z",
                "started_at": "2024-02-15T10:30:05Z",
                "current_step": 5,
                "total_steps": 15,
                "progress_message": "Clicking search button"
            }
        }


class TaskResult(BaseModel):
    """Response model for task result"""
    job_id: str
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    duration: Optional[float] = Field(None, description="Execution time in seconds")
    steps_completed: Optional[int] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "abc-123-def-456",
                "status": "SUCCESS",
                "result": {
                    "summary": "Found Playwright version 1.40.0",
                    "data": {"version": "1.40.0"}
                },
                "duration": 28.5,
                "steps_completed": 8
            }
        }


class TaskListResponse(BaseModel):
    """Response model for listing tasks"""
    total: int
    tasks: list[TaskStatusResponse]
    
    class Config:
        json_schema_extra = {
            "example": {
                "total": 2,
                "tasks": [
                    {
                        "job_id": "abc-123",
                        "status": "RUNNING",
                        "current_step": 3
                    },
                    {
                        "job_id": "def-456",
                        "status": "SUCCESS"
                    }
                ]
            }
        }


class HealthResponse(BaseModel):
    """Response model for health check"""
    status: str = "healthy"
    redis_connected: bool
    workers_active: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "redis_connected": True,
                "workers_active": 2,
                "timestamp": "2024-02-15T10:30:00Z"
            }
        }


class ErrorResponse(BaseModel):
    """Response model for errors"""
    error: str
    detail: Optional[str] = None
    job_id: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": "Task not found",
                "detail": "No task with ID abc-123 exists",
                "job_id": "abc-123"
            }
        }
