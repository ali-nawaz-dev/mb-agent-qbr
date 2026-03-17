"""
MBApiFunction — Lambda handler.

Wraps the FastAPI application via Mangum (ASGI adapter) so it can be
served from API Gateway HTTP API without any code changes to app/.

Deployment package: handler.py + app source modules (copied by Makefile).
Dependencies: fastapi, mangum, uvicorn — see requirements.txt.
Heavy deps (pandas, AI libs) are provided via Lambda layers.
"""
from __future__ import annotations

import os
import sys

# Ensure /var/task is on sys.path so all copied source modules are importable.
# This is a no-op locally but is required when Lambda cold-starts.
_task_root = os.environ.get("LAMBDA_TASK_ROOT", "/var/task")
if _task_root not in sys.path:
    sys.path.insert(0, _task_root)

from mangum import Mangum  # noqa: E402
from app.main import app   # noqa: E402

# Mangum translates API Gateway HTTP API (payload v2) events into ASGI.
# lifespan="off" skips startup/shutdown lifecycle events which aren't
# meaningful inside a Lambda invocation.
lambda_handler = Mangum(app, lifespan="off")
