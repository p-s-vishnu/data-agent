"""Shared FastAPI dependencies for database and Redis connections."""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.memory.redis_store import get_redis_client

engine = create_async_engine(settings.database_url, echo=False)
async_session_factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db_session():
    async with async_session_factory() as session:
        yield session


async def get_redis():
    client = await get_redis_client()
    try:
        yield client
    finally:
        await client.aclose()
