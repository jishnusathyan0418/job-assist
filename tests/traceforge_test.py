import os
from dotenv import load_dotenv
from traceforge import TraceForge

load_dotenv()  # Reads the .env file in your app folder
client = TraceForge(
    api_key=os.environ["TRACEFORGE_API_KEY"],
    endpoint=os.getenv("TRACEFORGE_ENDPOINT", "http://localhost:8000/api/v1/events"),
)

try:
    raise RuntimeError("TraceForge connection test")
except Exception as exc:
    client.capture_exception(exc, environment="development")