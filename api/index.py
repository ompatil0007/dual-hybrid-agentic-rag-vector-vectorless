"""
Vercel Serverless Function Entry Point for FastAPI ASGI Application.
Imports and exposes the root FastAPI app.
"""

import sys
from pathlib import Path

# Add project root directory to Python path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from server import app
