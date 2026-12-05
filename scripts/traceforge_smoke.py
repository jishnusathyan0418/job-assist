import os

from dotenv import load_dotenv
from traceforge import TraceForge


def main():
    configured_key = os.getenv("TRACEFORGE_API_KEY")
    load_dotenv()
    api_key = (
        configured_key
        if configured_key is not None
        else os.getenv("TRACEFORGE_API_KEY", "")
    ).strip()
    if not api_key:
        raise SystemExit(
            "Set TRACEFORGE_API_KEY in the root .env before running this check."
        )

    client = TraceForge(
        api_key=api_key,
        endpoint=os.getenv(
            "TRACEFORGE_ENDPOINT", "http://localhost:8000/api/v1/events"
        ),
    )
    try:
        raise RuntimeError("TraceForge connection test")
    except RuntimeError as error:
        client.capture_exception(error, environment="development")
    print("TraceForge test event sent.")


if __name__ == "__main__":
    main()