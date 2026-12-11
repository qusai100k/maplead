"""Application configuration and secure local settings management."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

PROVIDER_OPENSTREETMAP = "openstreetmap"
PROVIDER_GOOGLE_PLACES = "google_places"
PROVIDER_MOCK = "mock"
VALID_PROVIDERS = (PROVIDER_OPENSTREETMAP, PROVIDER_GOOGLE_PLACES, PROVIDER_MOCK)


def default_data_dir() -> Path:
    """Return the user-local data directory for MAPLEAD."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "MAPLEAD"


@dataclass
class AppConfig:
    """Runtime configuration loaded from environment variables and local config."""

    data_provider: str = PROVIDER_OPENSTREETMAP
    google_places_api_key: str = ""
    force_mock_mode: bool = False
    db_path: Path = field(default_factory=lambda: default_data_dir() / "maplead_crm.db")
    log_level: str = "INFO"
    request_timeout_seconds: int = 20
    max_retries: int = 3
    retry_backoff_seconds: float = 1.0
    osm_rate_limit_seconds: float = 1.0
    osm_cache_ttl_seconds: int = 300
    osm_user_agent: str = "MAPLEAD/0.2.0 (OpenStreetMap Lead Discovery Desktop App)"
    local_config_path: Path = field(default_factory=lambda: default_data_dir() / "config.json")

    def __repr__(self) -> str:
        return (
            f"AppConfig(provider={self.effective_provider!r}, "
            f"api_key={self.masked_api_key!r}, "
            f"mock_mode={self.is_mock_mode}, db_path={str(self.db_path)!r})"
        )

    @property
    def effective_provider(self) -> str:
        """Resolve the active data provider based on mock flags and credentials."""
        if self.force_mock_mode or self.data_provider == PROVIDER_MOCK:
            return PROVIDER_MOCK
        if self.data_provider == PROVIDER_GOOGLE_PLACES:
            if not self.google_places_api_key.strip():
                return PROVIDER_MOCK
            return PROVIDER_GOOGLE_PLACES
        return PROVIDER_OPENSTREETMAP

    @property
    def is_mock_mode(self) -> bool:
        """True when mock mode is explicitly enabled or Google Places is selected without a key."""
        return self.effective_provider == PROVIDER_MOCK

    @property
    def masked_api_key(self) -> str:
        """Return a redacted representation of the optional Google API key."""
        key = self.google_places_api_key.strip()
        if not key:
            return "(not set)"
        if len(key) <= 8:
            return "*" * len(key)
        return f"{key[:4]}...{key[-4:]}"

    def validate(self) -> List[str]:
        """Validate configuration and return a list of validation errors."""
        errors: List[str] = []
        if self.data_provider not in VALID_PROVIDERS:
            errors.append(f"data_provider must be one of {VALID_PROVIDERS}.")
        if self.request_timeout_seconds <= 0:
            errors.append("request_timeout_seconds must be positive.")
        if self.max_retries < 0:
            errors.append("max_retries cannot be negative.")
        if self.retry_backoff_seconds < 0:
            errors.append("retry_backoff_seconds cannot be negative.")
        if self.osm_rate_limit_seconds < 0:
            errors.append("osm_rate_limit_seconds cannot be negative.")
        if (
            self.data_provider == PROVIDER_GOOGLE_PLACES
            and not self.force_mock_mode
            and self.google_places_api_key
        ):
            key = self.google_places_api_key.strip()
            if len(key) < 20 or " " in key:
                errors.append(
                    "GOOGLE_PLACES_API_KEY appears malformed (must be >= 20 chars with no spaces)."
                )
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if self.log_level.upper() not in valid_levels:
            errors.append(f"log_level must be one of {sorted(valid_levels)}.")
        return errors

    def save_local_overrides(
        self,
        api_key: Optional[str] = None,
        force_mock_mode: Optional[bool] = None,
        data_provider: Optional[str] = None,
    ) -> None:
        """Persist user settings to local config JSON (outside git repo)."""
        self.local_config_path.parent.mkdir(parents=True, exist_ok=True)
        existing: Dict[str, Any] = {}
        if self.local_config_path.exists():
            try:
                existing = json.loads(self.local_config_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                existing = {}

        if api_key is not None:
            self.google_places_api_key = api_key.strip()
            existing["google_places_api_key"] = self.google_places_api_key
        if force_mock_mode is not None:
            self.force_mock_mode = force_mock_mode
            existing["force_mock_mode"] = force_mock_mode
        if data_provider is not None and data_provider in VALID_PROVIDERS:
            self.data_provider = data_provider
            existing["data_provider"] = data_provider

        self.local_config_path.write_text(
            json.dumps(existing, indent=2),
            encoding="utf-8",
        )
        if os.name != "nt":
            try:
                os.chmod(self.local_config_path, 0o600)
            except OSError:
                pass


def load_config(
    env_file: Optional[Path] = None,
    local_config_path: Optional[Path] = None,
) -> AppConfig:
    """Load configuration from .env, environment variables, and local config JSON."""
    if env_file is not None and env_file.exists():
        load_dotenv(dotenv_path=env_file, override=False)
    else:
        load_dotenv(override=False)

    data_dir = default_data_dir()
    cfg_path = local_config_path or (data_dir / "config.json")

    local_data: Dict[str, Any] = {}
    if cfg_path.exists():
        try:
            local_data = json.loads(cfg_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            local_data = {}

    env_provider = os.environ.get("MAPLEAD_PROVIDER", "").strip().lower()
    data_provider = env_provider or str(
        local_data.get("data_provider", PROVIDER_OPENSTREETMAP)
    ).strip().lower()
    if data_provider not in VALID_PROVIDERS:
        data_provider = PROVIDER_OPENSTREETMAP

    env_key = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()
    api_key = env_key or str(local_data.get("google_places_api_key", "")).strip()

    env_mock = os.environ.get("MAPLEAD_MOCK_MODE", "").strip().lower()
    if env_mock in {"1", "true", "yes"}:
        force_mock = True
    elif env_mock in {"0", "false", "no"}:
        force_mock = False
    else:
        force_mock = bool(local_data.get("force_mock_mode", False))

    db_env = os.environ.get("MAPLEAD_DB_PATH", "").strip()
    db_path = Path(db_env) if db_env else (data_dir / "maplead_crm.db")

    log_level = os.environ.get("MAPLEAD_LOG_LEVEL", "INFO").strip().upper() or "INFO"

    return AppConfig(
        data_provider=data_provider,
        google_places_api_key=api_key,
        force_mock_mode=force_mock,
        db_path=db_path,
        log_level=log_level,
        local_config_path=cfg_path,
    )
