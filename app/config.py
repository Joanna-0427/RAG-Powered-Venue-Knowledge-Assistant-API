from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app:app@localhost:5432/venue_rag"

    embedding_model_name: str = "all-MiniLM-L6-v2"
    embedding_dimensions: int = 384

    chunk_size_chars: int = 700
    chunk_overlap_chars: int = 120

    hybrid_semantic_weight: float = 0.72

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-3-5-haiku-20241022"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"

    answer_max_tokens: int = 512


@lru_cache
def get_settings() -> Settings:
    return Settings()
