"""Run from the root with python -m uvicorn backend.server:app."""
import asyncio
import logging
import os
from pathlib import Path
import sys

import httpx
from dotenv import load_dotenv
from fastapi import Request
from fastapi.responses import JSONResponse

# Keep the original `cd backend; uvicorn server:app` command working.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.product import create_app
from traceforge import TraceForge

load_dotenv()
logger = logging.getLogger(__name__)
api_key = os.getenv("TRACEFORGE_API_KEY", "").strip()
client = TraceForge(
    api_key=api_key,
    endpoint=os.getenv("TRACEFORGE_ENDPOINT", "http://localhost:8000/api/v1/events"),
) if api_key else None
if client is None:
    logger.warning(
        "TraceForge exception reporting is disabled because TRACEFORGE_API_KEY is unset"
    )

app = create_app()

if os.getenv("ENVIRONMENT", "development").lower() != "production":
    @app.get("/__traceforge_test_error")
    async def traceforge_test_error():
        raise RuntimeError("TraceForge test from Job Automation")

@app.exception_handler(Exception)
async def report_unhandled_error(request: Request, error: Exception):
    logger.error(
        "Unhandled error on %s %s",
        request.method,
        request.url.path,
        exc_info=(type(error), error, error.__traceback__),
    )
    if client is not None:
        try:
            await asyncio.to_thread(
                client.capture_exception,
                error,
                environment=os.getenv("ENVIRONMENT", "development"),
            )
        except httpx.HTTPError:
            logger.exception("Could not send this error to TraceForge")

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"},
    )