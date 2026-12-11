from __future__ import annotations

from app.db.database import get_db
from app.main import app

# Ensure bundled SQLite DB is copied to /tmp and initialized on Vercel cold start
get_db().init_db()

__all__ = ["app"]
