from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env from the backend directory regardless of the current working directory,
# so configuration never depends on where the application is launched from.
_ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ENV_FILE), extra="ignore")

    app_name: str = "SheriaAI Tanzania"
    environment: str = "development"  # development | production
    log_level: str = "INFO"

    # Database. Set DATABASE_URL in .env, for example:
    # postgresql+psycopg://sheria_user:<password>@127.0.0.1:5432/sheria
    # URL-encode special characters in the password. No credentials are hardcoded here.
    database_url: str = "postgresql+psycopg://sheria_user@127.0.0.1:5432/sheria"

    # Security
    jwt_secret: str = "change-me-in-env"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14
    cors_origins: str = "http://localhost:3000"
    chat_rate_limit_per_minute: int = 12
    max_upload_mb: int = 60

    # Storage for original uploaded documents
    storage_dir: str = "./storage"

    # LLM (provider-agnostic): anthropic | openai | mock
    llm_provider: str = "mock"
    llm_model: str = "claude-sonnet-5-5"
    llm_api_key: str = ""
    llm_base_url: str = ""  # for openai-compatible servers (OpenAI, Ollama, vLLM, ...)
    llm_max_tokens: int = 1500
    llm_temperature: float = 0.1
    llm_timeout_seconds: int = 90

    # Embeddings: local | openai | hash
    embedding_provider: str = "local"
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_dim: int = 384  # fixed in the DB schema; changing it needs a migration + reindex
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_batch_size: int = 32

    # Retrieval
    retrieval_top_k: int = 8
    retrieval_candidate_k: int = 30
    similarity_floor: float = 0.70  # cosine similarity at/below this counts as 0 (model dependent)
    min_relevance: float = 0.30  # chunks scoring below this are dropped
    low_confidence_threshold: float = 0.50  # best score below this flags the answer for review
    max_chunks_per_provision: int = 2

    # Ingestion
    chunk_max_chars: int = 1800
    chunk_overlap_chars: int = 150

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
