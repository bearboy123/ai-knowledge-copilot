from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings, read from environment variables or a local `.env` file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_provider: Literal["fake", "azure"] = "fake"
    embeddings_provider: Literal["fake", "azure"] = "fake"
    vector_store: Literal["local", "azure"] = "local"
    local_index_path: Path = Path("data/index.json")
    web_dist: Path = Path("web/dist")
    top_k: int = Field(default=4, ge=1)
    min_relevance: float = Field(default=0.2, ge=0.0, le=1.0)
    embedding_dimensions: int = Field(default=1536, ge=1)
    llm_prompt_price_per_1k_usd: float = Field(default=0.0, ge=0.0)
    llm_completion_price_per_1k_usd: float = Field(default=0.0, ge=0.0)
    llm_max_tokens: int = Field(default=500, ge=1)

    azure_openai_endpoint: str = ""
    azure_openai_key: SecretStr = SecretStr("")
    azure_openai_chat_deployment: str = ""
    azure_openai_embeddings_deployment: str = ""
    azure_openai_api_version: str = "2024-06-01"

    azure_search_endpoint: str = ""
    azure_search_key: SecretStr = SecretStr("")
    azure_search_index: str = "docs"

    content_safety_endpoint: str = ""
    content_safety_key: SecretStr = SecretStr("")

    api_key: SecretStr = SecretStr("")
