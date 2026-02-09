"""Redis-backed conversation memory and query cache."""

import json

import redis.asyncio as redis

from app.config import settings


async def get_redis_client() -> redis.Redis:
    return redis.from_url(settings.redis_url, decode_responses=True)


async def load_conversation(client: redis.Redis, conversation_id: str) -> list[dict]:
    """Load message history for a conversation."""
    key = f"conversation:{conversation_id}"
    data = await client.get(key)
    if data:
        return json.loads(data)
    return []


async def save_conversation(
    client: redis.Redis,
    conversation_id: str,
    messages: list[dict],
) -> None:
    """Persist message history with a TTL."""
    key = f"conversation:{conversation_id}"
    await client.setex(key, settings.conversation_ttl, json.dumps(messages, default=str))


async def clear_conversation(client: redis.Redis, conversation_id: str) -> None:
    """Remove a conversation from Redis."""
    await client.delete(f"conversation:{conversation_id}")
