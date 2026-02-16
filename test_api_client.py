"""
Test client for Browser Automation API
Demonstrates how to use the API programmatically
"""

import requests
import time
from typing import Optional


class BrowserAutomationClient:
    """Client for interacting with Browser Automation API"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip("/")
    
    def create_task(self, task: str, priority: int = 5, timeout: int = 300) -> dict:
        """
        Create a new automation task
        
        Args:
            task: Natural language description
            priority: Task priority (0-9)
            timeout: Maximum execution time in seconds
            
        Returns:
            dict: Task creation response with job_id
        """
        response = requests.post(
            f"{self.base_url}/tasks",
            json={
                "task": task,
                "priority": priority,
                "timeout": timeout
            }
        )
        response.raise_for_status()
        return response.json()
    
    def get_status(self, job_id: str) -> dict:
        """Get task status"""
        response = requests.get(f"{self.base_url}/tasks/{job_id}")
        response.raise_for_status()
        return response.json()
    
    def get_result(self, job_id: str) -> dict:
        """Get task result"""
        response = requests.get(f"{self.base_url}/tasks/{job_id}/result")
        response.raise_for_status()
        return response.json()
    
    def cancel_task(self, job_id: str) -> dict:
        """Cancel a running task"""
        response = requests.delete(f"{self.base_url}/tasks/{job_id}")
        response.raise_for_status()
        return response.json()
    
    def list_tasks(self, status: Optional[str] = None, limit: int = 10) -> dict:
        """List tasks"""
        params = {"limit": limit}
        if status:
            params["status"] = status
        
        response = requests.get(f"{self.base_url}/tasks", params=params)
        response.raise_for_status()
        return response.json()
    
    def health_check(self) -> dict:
        """Check API health"""
        response = requests.get(f"{self.base_url}/health")
        response.raise_for_status()
        return response.json()
    
    def wait_for_result(self, job_id: str, poll_interval: int = 2, timeout: int = 600) -> dict:
        """
        Wait for task to complete and return result
        
        Args:
            job_id: Task ID
            poll_interval: Seconds between status checks
            timeout: Maximum wait time in seconds
            
        Returns:
            dict: Task result
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            status = self.get_status(job_id)
            
            if status["status"] == "SUCCESS":
                return self.get_result(job_id)
            elif status["status"] == "FAILURE":
                raise Exception(f"Task failed: {status.get('error')}")
            elif status["status"] == "CANCELLED":
                raise Exception("Task was cancelled")
            
            print(f"Status: {status['status']} - Step {status.get('current_step', 0)}/{status.get('total_steps', '?')}")
            time.sleep(poll_interval)
        
        raise TimeoutError(f"Task did not complete within {timeout} seconds")


# Example usage
if __name__ == "__main__":
    # Initialize client
    client = BrowserAutomationClient()
    
    # Check API health
    print("Checking API health...")
    health = client.health_check()
    print(f"✅ API Status: {health['status']}")
    print(f"✅ Redis Connected: {health['redis_connected']}")
    print(f"✅ Active Workers: {health['workers_active']}")
    print()
    
    # Create a task
    print("Creating automation task...")
    task_response = client.create_task(
        task="Plan an itinerary for a trip to Japan for 5 days, first find top offbeat places to visit in Japan, then plan an itinerary for a trip to Japan for 5 day",
        priority=5
    )
    job_id = task_response["job_id"]
    print(f"✅ Task created: {job_id}")
    print()
    
    # Wait for result
    print("Waiting for task to complete...")
    try:
        result = client.wait_for_result(job_id, poll_interval=2)
        print("\n✅ Task completed successfully!")
        print(f"Result: {result['result']}")
        print(f"Duration: {result.get('duration', 'N/A')} seconds")
    except Exception as e:
        print(f"\n❌ Task failed: {e}")
    
    # List all tasks
    print("\nListing recent tasks...")
    tasks = client.list_tasks(limit=5)
    print(f"Total tasks: {tasks['total']}")
    for task in tasks['tasks']:
        print(f"  - {task['job_id']}: {task['status']}")
