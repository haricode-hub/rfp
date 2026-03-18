"""Application configuration using Pydantic Settings"""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # API Settings
    app_name: str = "RFP Knowledge Ingestion API"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # CORS Settings
    cors_origins: List[str] = ["*"]
    cors_allow_credentials: bool = True
    cors_allow_methods: List[str] = ["*"]
    cors_allow_headers: List[str] = ["*"]

    # OpenRouter API
    openrouter_api_key: str = ""
    openrouter_model: str = "openai/gpt-4o-mini"
    embedding_model: str = "text-embedding-3-large"

    # Paths
    upload_dir: Path = Path("uploads")
    qdrant_path: str = "./qdrant_data"

    # LlamaIndex Settings
    chunk_size: int = 1024
    chunk_overlap: int = 200

    # Vector Store
    collection_name: str = "rfp_knowledge"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()
