# backend/db/session.py
from __future__ import annotations

import os
import logging
from pathlib import Path
from typing import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

log = logging.getLogger("db.session")

def _load_env_best_effort():
    # 1) cwd/.env
    p = Path(os.getcwd()) / ".env"
    if p.exists():
        load_dotenv(str(p), override=False)
        return

    # 2) backend/.env
    backend_dir = Path(__file__).resolve().parent.parent  # backend/
    p = backend_dir / ".env"
    if p.exists():
        load_dotenv(str(p), override=False)
        return

    # 3) repo root .env
    p = backend_dir.parent / ".env"
    if p.exists():
        load_dotenv(str(p), override=False)
        return

_load_env_best_effort()

DATABASE_URL = (os.environ.get("DATABASE_URL") or "").strip()

engine = None  # IMPORTANT: must exist for db/__init__.py imports
SessionLocal = None  # type: ignore

if DATABASE_URL:
    try:
        engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
        )
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        log.info("DB engine created")
    except Exception:
        log.exception("Failed to create DB engine")
        engine = None
        SessionLocal = None
else:
    log.warning("DATABASE_URL not set; DB features disabled")

def get_db() -> Generator[Session, None, None]:
    if SessionLocal is None:
        raise RuntimeError("DB is not configured (missing/invalid DATABASE_URL)")
    db = SessionLocal()
    try:
        yield db
    finally:
        try:
            db.close()
        except Exception:
            pass