"""Vercel entrypoint.

Vercel's Python runtime serves the ASGI callable it finds in this module.
Everything else lives in ``app/`` exactly as it does locally.
"""

from app.main import app


__all__ = ["app"]
