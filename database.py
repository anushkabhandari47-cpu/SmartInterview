"""
Database module for SmartInterview.
Re-exports core database components for backward compatibility.
"""
from app.core.database import Base, engine, SessionLocal, get_db, init_db
from app.core.config import DATABASE_URL

__all__ = ["Base", "engine", "SessionLocal", "get_db", "init_db", "DATABASE_URL"]