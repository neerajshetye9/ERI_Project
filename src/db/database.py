"""
Database connection and async session management.
Supports PostgreSQL (production/docker) with automatic SQLite fallback.
"""

import os
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from src.config import settings
from src.db.models import Base

# Determine database engine with graceful fallback
db_url = settings.DATABASE_URL
try:
    import asyncpg  # type: ignore
    has_asyncpg = True
except ImportError:
    has_asyncpg = False

# Fallback to SQLite if asyncpg is not installed or explicitly requested
if not has_asyncpg or os.environ.get("USE_SQLITE", "0") == "1":
    db_url = settings.SQLITE_FALLBACK_URL

os.makedirs("./data", exist_ok=True)

engine = create_async_engine(
    db_url,
    echo=False,
    future=True,
    pool_pre_ping=True if "postgresql" in db_url else False,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def init_db() -> None:
    """Create tables if they do not exist."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency yielding async database sessions."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
