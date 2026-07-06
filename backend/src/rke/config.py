"""
rke/config.py
=============
Centralized configuration module for the Research Knowledge Engine.

Architecture Decision:
    All configuration is loaded from config/settings.yaml and can be
    overridden via environment variables using the RKE_ prefix.
    This follows the 12-factor app methodology.

    The Settings class is a singleton loaded once at startup and
    injected into services via dependency injection.

Usage:
    from rke.config import get_settings
    settings = get_settings()
    model_name = settings.embeddings.model_name
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
import os
from dotenv import load_dotenv
# Load dotenv and override existing system env vars (like ANTHROPIC_API_KEY=ollama)
load_dotenv(override=True)

# Clean up ANTHROPIC_BASE_URL if it points to local Ollama/mock to use the real Anthropic endpoint
if "ANTHROPIC_BASE_URL" in os.environ and ("localhost" in os.environ["ANTHROPIC_BASE_URL"] or "127.0.0.1" in os.environ["ANTHROPIC_BASE_URL"] or "11434" in os.environ["ANTHROPIC_BASE_URL"]):
    del os.environ["ANTHROPIC_BASE_URL"]

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# ─────────────────────────────────────────────────────────────
# Sub-configuration models
# ─────────────────────────────────────────────────────────────

class ProjectConfig(BaseModel):
    """Top-level project metadata."""
    name: str = "Research Knowledge Engine"
    version: str = "0.1.0"
    environment: Literal["development", "production"] = "development"


class PathsConfig(BaseModel):
    """All filesystem paths used by the system."""
    data_dir: Path = Path("data")
    papers_dir: Path = Path("data/papers")
    extractions_dir: Path = Path("data/extractions")
    cache_dir: Path = Path("data/cache")
    knowledge_dir: Path = Path("knowledge")
    logs_dir: Path = Path("logs")

    def ensure_all(self) -> None:
        """Create all directories if they don't exist."""
        for field_name in self.model_fields:
            path: Path = getattr(self, field_name)
            path.mkdir(parents=True, exist_ok=True)


class LLMConfig(BaseModel):
    """Configuration for the LLM extraction pipeline (Claude Sonnet 4)."""
    provider: Literal["anthropic"] = "anthropic"
    model: str = "claude-sonnet-4-5"
    max_tokens: int = Field(default=8192, ge=1024, le=32768)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    max_retries: int = Field(default=3, ge=1, le=10)
    retry_delay_seconds: float = Field(default=2.0, ge=0.5)


class EmbeddingsConfig(BaseModel):
    """Configuration for local embedding model."""
    model_name: str = "BAAI/bge-base-en-v1.5"
    device: Literal["cpu", "cuda", "mps"] = "cpu"
    batch_size: int = Field(default=32, ge=1, le=256)
    normalize: bool = True


class FAISSConfig(BaseModel):
    """Configuration for FAISS vector index."""
    index_type: Literal["Flat", "IVF"] = "Flat"
    metric: Literal["cosine", "l2"] = "cosine"
    index_path: Path = Path("data/embeddings/entity_index.faiss")
    id_map_path: Path = Path("data/embeddings/entity_id_map.json")


class GraphConfig(BaseModel):
    """Configuration for graph construction and traversal."""
    persistence_path: Path = Path("knowledge/graph.pkl")
    min_confidence_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    max_traversal_depth: int = Field(default=5, ge=1, le=10)
    default_relationship_confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class NormalizationConfig(BaseModel):
    """Configuration for the normalization pipeline."""
    similarity_threshold: float = Field(default=0.85, ge=0.5, le=1.0)
    fuzzy_threshold: float = Field(default=0.90, ge=0.5, le=1.0)
    enable_embedding_matching: bool = True


class ReasoningConfig(BaseModel):
    """Configuration for the reasoning engine."""
    max_results: int = Field(default=10, ge=1, le=100)
    max_traversal_hops: int = Field(default=4, ge=1, le=10)
    confidence_decay_per_hop: float = Field(default=0.1, ge=0.0, le=0.5)
    min_evidence_count: int = Field(default=1, ge=1)
    use_llm_formatting: bool = True


class PaperFetcherConfig(BaseModel):
    """Configuration for arXiv paper fetching."""
    source: Literal["arxiv"] = "arxiv"
    default_categories: list[str] = ["cs.CL", "cs.LG", "cs.AI", "stat.ML"]
    max_papers_per_fetch: int = Field(default=20, ge=1, le=200)
    download_timeout_seconds: int = Field(default=30, ge=5)


class APIConfig(BaseModel):
    """FastAPI server configuration."""
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1024, le=65535)
    reload: bool = True
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
    ]


class LoggingConfig(BaseModel):
    """Logging configuration."""
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    format: Literal["rich", "json"] = "rich"
    log_to_file: bool = True
    log_file: Path = Path("logs/rke.log")
    max_bytes: int = 10_485_760  # 10 MB
    backup_count: int = 5


# ─────────────────────────────────────────────────────────────
# Root settings model
# ─────────────────────────────────────────────────────────────

class Settings(BaseSettings):
    """
    Root settings object.

    Loads from config/settings.yaml first, then allows
    environment variable overrides with RKE_ prefix.

    Example env override:
        RKE_LLM__MODEL=claude-haiku-3 will set llm.model
    """

    model_config = SettingsConfigDict(
        env_prefix="RKE_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # Allow ANTHROPIC_API_KEY and other env vars to be present
    )

    project: ProjectConfig = ProjectConfig()
    paths: PathsConfig = PathsConfig()
    llm: LLMConfig = LLMConfig()
    embeddings: EmbeddingsConfig = EmbeddingsConfig()
    faiss: FAISSConfig = FAISSConfig()
    graph: GraphConfig = GraphConfig()
    normalization: NormalizationConfig = NormalizationConfig()
    reasoning: ReasoningConfig = ReasoningConfig()
    paper_fetcher: PaperFetcherConfig = PaperFetcherConfig()
    api: APIConfig = APIConfig()
    logging: LoggingConfig = LoggingConfig()

    @classmethod
    def from_yaml(cls, yaml_path: Path) -> "Settings":
        """
        Load settings from a YAML file, then apply env var overrides.

        This is the primary factory method. Call get_settings() for
        the cached singleton.
        """
        if yaml_path.exists():
            with open(yaml_path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        else:
            data = {}
        return cls(**data)


# ─────────────────────────────────────────────────────────────
# Singleton accessor
# ─────────────────────────────────────────────────────────────

_CONFIG_PATH = Path("config/settings.yaml")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return the global Settings singleton.

    Loads from config/settings.yaml with env var overrides.
    Cached after first call — use reset_settings() in tests.
    """
    return Settings.from_yaml(_CONFIG_PATH)


def reset_settings() -> None:
    """Clear the settings cache. Used in tests to inject custom config."""
    get_settings.cache_clear()


# ─────────────────────────────────────────────────────────────
# Logging setup
# ─────────────────────────────────────────────────────────────

def configure_logging(settings: Settings | None = None) -> None:
    """
    Configure application-wide logging.

    Uses Rich for development (colorized, readable) and plain
    structured format for production.
    """
    if settings is None:
        settings = get_settings()

    cfg = settings.logging
    log_level = getattr(logging, cfg.level)

    handlers: list[logging.Handler] = []

    if cfg.format == "rich":
        try:
            from rich.logging import RichHandler
            handlers.append(
                RichHandler(
                    rich_tracebacks=True,
                    show_path=False,
                    markup=True,
                )
            )
        except ImportError:
            handlers.append(logging.StreamHandler())
    else:
        handlers.append(logging.StreamHandler())

    if cfg.log_to_file:
        import logging.handlers as lh
        log_file = cfg.log_file
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = lh.RotatingFileHandler(
            log_file,
            maxBytes=cfg.max_bytes,
            backupCount=cfg.backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
            )
        )
        handlers.append(file_handler)

    logging.basicConfig(
        level=log_level,
        handlers=handlers,
        force=True,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("anthropic").setLevel(logging.WARNING)
