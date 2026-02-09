from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    litellm_base_url: str = "http://litellm-proxy:4000/v1"
    litellm_model: str = "gpt-4.1"
    litellm_master_key: str = "sk-local-dev-key"
    redis_url: str = "redis://redis:6379/0"
    database_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/ecommerce"
    conversation_ttl: int = 86400  # 24 hours
    query_cache_ttl: int = 300  # 5 minutes
    sql_row_limit: int = 100
    sql_timeout_seconds: int = 10

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
