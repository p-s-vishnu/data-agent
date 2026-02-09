import hashlib
import json
import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings

FORBIDDEN_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|EXEC)\b",
    re.IGNORECASE,
)


def _validate_sql(sql: str) -> str:
    """Ensure the query is a read-only SELECT statement."""
    stripped = sql.strip().rstrip(";")
    if not stripped.upper().startswith("SELECT"):
        raise ValueError("Only SELECT queries are permitted.")
    if FORBIDDEN_PATTERN.search(stripped):
        raise ValueError("Query contains forbidden keywords.")
    return stripped


def cache_key(sql: str) -> str:
    return f"sql_cache:{hashlib.sha256(sql.encode()).hexdigest()}"


async def query_database(
    sql: str,
    session: AsyncSession,
    redis_client=None,
) -> list[dict]:
    """Execute a read-only SQL query against the e-commerce database.

    Returns rows as a list of dicts, capped at the configured row limit.
    Results are cached in Redis for `query_cache_ttl` seconds when a
    Redis client is provided.
    """
    validated = _validate_sql(sql)

    # Check cache
    if redis_client:
        cached = await redis_client.get(cache_key(validated))
        if cached:
            return json.loads(cached)

    # Execute with timeout
    limited = f"{validated} LIMIT {settings.sql_row_limit}"
    result = await session.execute(
        text(limited).execution_options(
            timeout=settings.sql_timeout_seconds,
        )
    )
    rows = [dict(row._mapping) for row in result.fetchall()]

    # Populate cache
    if redis_client and rows:
        await redis_client.setex(
            cache_key(validated),
            settings.query_cache_ttl,
            json.dumps(rows, default=str),
        )

    return rows
