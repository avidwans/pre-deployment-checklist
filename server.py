"""
Server entry point — starts the FastAPI app with Uvicorn.

Usage:
    python server.py                        # defaults: host=0.0.0.0, port=8000
    python server.py --host 127.0.0.1 --port 9000
    python server.py --reload               # dev mode with auto-reload
"""

import argparse
import os
import uvicorn
from dotenv import load_dotenv


load_dotenv(override=True)

def main():
    parser = argparse.ArgumentParser(description="Excel Microservices Tag Agent API Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload (dev mode)")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise EnvironmentError(
            "OPENAI_API_KEY environment variable is not set.\n"
            "Export it before starting: export OPENAI_API_KEY=sk-..."
        )

    print(f"\n{'='*55}")
    print("  Excel Microservices Tag Agent — API Server")
    print(f"{'='*55}")
    print(f"  Listening : http://{args.host}:{args.port}")
    print(f"  Docs      : http://{args.host}:{args.port}/docs")
    print(f"  Health    : http://{args.host}:{args.port}/health")
    print(f"{'='*55}\n")

    uvicorn.run(
        "api:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
