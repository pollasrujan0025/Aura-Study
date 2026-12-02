"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

# Load backend/.env if present (safe no-op in production where env vars are injected)
_BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(_BACKEND_DIR / ".env")


def _parse_csv(raw: str, default: list[str]) -> list[str]:
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return items or default


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for Aura Study API."""

    gemini_api_key: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip()
    )
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
        or "gemini-3.8-flash"
    )
    gemini_fallback_models: list[str] = field(
        default_factory=lambda: _parse_csv(
            os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.5-flash,gemini-3.5-flash-lite"),
            ["gemini-3.5-flash", "gemini-3.5-flash-lite"],
        )
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_csv(os.getenv("CORS_ORIGINS", "*"), ["*"])
    )
    max_upload_bytes: int = field(
        default_factory=lambda: int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
    )

    def candidate_models(self) -> list[str]:
        """Return deduplicated model list starting with the configured primary model."""
        seen: set[str] = set()
        ordered: list[str] = []
        for model in [self.gemini_model, *self.gemini_fallback_models]:
            if model and model not in seen:
                seen.add(model)
                ordered.append(model)
        return ordered


def get_settings() -> Settings:
    """Create a fresh Settings snapshot from current environment variables."""
    return Settings()
