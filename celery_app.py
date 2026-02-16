"""
Celery application and task definitions for browser automation
"""

import asyncio
import logging
from celery import Celery, Task
from celery.signals import task_prerun, task_postrun, task_failure
from datetime import datetime
from config import settings
from production_agent import BrowserAgent

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create Celery app
celery_app = Celery(
    'browser_automation',
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=settings.CELERY_TASK_TRACK_STARTED,
    task_time_limit=settings.CELERY_TASK_TIME_LIMIT,
    task_soft_time_limit=settings.CELERY_TASK_SOFT_TIME_LIMIT,
    task_acks_late=True,  # Acknowledge task after completion
    worker_prefetch_multiplier=1,  # One task at a time per worker
    result_expires=3600,  # Results expire after 1 hour
)


class CallbackTask(Task):
    """Custom task class with callbacks"""
    
    def on_success(self, retval, task_id, args, kwargs):
        """Called when task succeeds"""
        logger.info(f"Task {task_id} completed successfully")
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Called when task fails"""
        logger.error(f"Task {task_id} failed: {exc}")
    
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Called when task is retried"""
        logger.warning(f"Task {task_id} retrying: {exc}")


@celery_app.task(
    bind=True,
    base=CallbackTask,
    name='browser_automation.run_task',
    max_retries=2,
    default_retry_delay=60
)
def run_browser_automation(self, task_description: str) -> dict:
    """
    Execute browser automation task
    
    Args:
        task_description: Natural language task description
        
    Returns:
        dict: Task result with status and data
    """
    task_id = self.request.id
    logger.info(f"Starting browser automation task {task_id}: {task_description}")
    
    try:
        # Update task state to RUNNING
        self.update_state(
            state='RUNNING',
            meta={
                'status': 'running',
                'started_at': datetime.utcnow().isoformat(),
                'current_step': 0,
                'total_steps': settings.MAX_STEPS
            }
        )
        
        # Progress callback to update Celery task state
        def update_progress(current_step: int, total_steps: int):
            self.update_state(
                state='RUNNING',
                meta={
                    'status': 'running',
                    'started_at': datetime.utcnow().isoformat(),
                    'current_step': current_step,
                    'total_steps': total_steps,
                    'progress_message': f'Executing step {current_step}/{total_steps}'
                }
            )
        
        # Create and run browser agent with progress callback
        agent = BrowserAgent(task_description, progress_callback=update_progress)
        
        # Run async agent in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            result = loop.run_until_complete(agent.start())
        finally:
            loop.close()
        
        logger.info(f"Task {task_id} completed successfully")
        
        return {
            'status': 'success',
            'task_id': task_id,
            'result': result if result else {'summary': 'Task completed'},
            'completed_at': datetime.utcnow().isoformat()
        }
        
    except Exception as exc:
        logger.error(f"Task {task_id} failed: {exc}", exc_info=True)
        
        # Retry on certain errors
        if isinstance(exc, (ConnectionError, TimeoutError)):
            raise self.retry(exc=exc)
        
        # Return failure result
        return {
            'status': 'failure',
            'task_id': task_id,
            'error': str(exc),
            'error_type': type(exc).__name__,
            'completed_at': datetime.utcnow().isoformat()
        }


# Celery signals for monitoring
@task_prerun.connect
def task_prerun_handler(task_id, task, *args, **kwargs):
    """Called before task execution"""
    logger.info(f"Task {task_id} starting: {task.name}")


@task_postrun.connect
def task_postrun_handler(task_id, task, *args, **kwargs):
    """Called after task execution"""
    logger.info(f"Task {task_id} finished: {task.name}")


@task_failure.connect
def task_failure_handler(task_id, exception, *args, **kwargs):
    """Called when task fails"""
    logger.error(f"Task {task_id} failed with exception: {exception}")


# Helper functions
def get_task_status(task_id: str) -> dict:
    """
    Get status of a task
    
    Args:
        task_id: Celery task ID
        
    Returns:
        dict: Task status information
    """
    from celery.result import AsyncResult
    
    result = AsyncResult(task_id, app=celery_app)
    
    response = {
        'job_id': task_id,
        'status': result.state,
    }
    
    if result.state == 'PENDING':
        response.update({
            'status': 'PENDING',
            'current_step': 0,
            'progress_message': 'Task is queued'
        })
    elif result.state == 'RUNNING':
        info = result.info or {}
        response.update({
            'status': 'RUNNING',
            'started_at': info.get('started_at'),
            'current_step': info.get('current_step'),
            'total_steps': info.get('total_steps'),
            'progress_message': info.get('progress_message', 'Task is running')
        })
    elif result.state == 'SUCCESS':
        response.update({
            'status': 'SUCCESS',
            'result': result.result
        })
    elif result.state == 'FAILURE':
        response.update({
            'status': 'FAILURE',
            'error': str(result.info)
        })
    
    return response


def cancel_task(task_id: str) -> bool:
    """
    Cancel a running task
    
    Args:
        task_id: Celery task ID
        
    Returns:
        bool: True if cancelled successfully
    """
    celery_app.control.revoke(task_id, terminate=True, signal='SIGKILL')
    logger.info(f"Task {task_id} cancelled")
    return True
