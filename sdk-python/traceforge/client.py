import os
import traceback
import uuid
import httpx

class TraceForge:
    def __init__(self, api_key: str, endpoint: str = "http://localhost:8000/api/v1/events", timeout: float = 2.0):
        self.api_key = api_key
        self.endpoint = endpoint
        self.timeout = timeout

    def capture_exception(self, exc: Exception, *, user_id: str | None = None, environment: str = "production", release: str | None = None):
        tb = traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []
        frames = [{"file": f.filename, "function": f.name, "line": f.lineno} for f in tb]
        payload = {
            "event_id": str(uuid.uuid4()),
            "environment": environment,
            "level": "error",
            "exception": {"type": exc.__class__.__name__, "message": str(exc)},
            "stack_trace": frames,
            "user_id": user_id,
            "release": release,
        }
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                self.endpoint,
                headers={"Authorization": f"TraceForge {self.api_key}"},
                json=payload,
            )
            response.raise_for_status()
            return response.json()
