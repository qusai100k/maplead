"""Tests for configuration loading, provider resolution, validation, and secret redaction."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.config import (
    PROVIDER_GOOGLE_PLACES,
    PROVIDER_MOCK,
    PROVIDER_OPENSTREETMAP,
    AppConfig,
)
from app.utils.logger import redact_secrets


class TestConfigAndSecurity(unittest.TestCase):
    def test_default_provider_is_openstreetmap_without_api_key(self) -> None:
        cfg = AppConfig()
        self.assertEqual(cfg.effective_provider, PROVIDER_OPENSTREETMAP)
        self.assertFalse(cfg.is_mock_mode)
        self.assertEqual(cfg.masked_api_key, "(not set)")

    def test_google_places_without_key_falls_back_to_mock_mode(self) -> None:
        cfg = AppConfig(
            data_provider=PROVIDER_GOOGLE_PLACES,
            google_places_api_key="",
            force_mock_mode=False,
        )
        self.assertEqual(cfg.effective_provider, PROVIDER_MOCK)
        self.assertTrue(cfg.is_mock_mode)

    def test_google_places_with_valid_key_uses_google_provider(self) -> None:
        cfg = AppConfig(
            data_provider=PROVIDER_GOOGLE_PLACES,
            google_places_api_key="AIzaSyDummyKeyValueForTesting1234567",
            force_mock_mode=False,
        )
        self.assertEqual(cfg.effective_provider, PROVIDER_GOOGLE_PLACES)
        self.assertFalse(cfg.is_mock_mode)
        self.assertEqual(cfg.masked_api_key, "AIza...4567")
        self.assertEqual(cfg.validate(), [])

    def test_validation_catches_malformed_key_and_bad_timeouts(self) -> None:
        cfg = AppConfig(
            data_provider=PROVIDER_GOOGLE_PLACES,
            google_places_api_key="short key",
            request_timeout_seconds=0,
            max_retries=-1,
            log_level="INVALID",
        )
        errors = cfg.validate()
        self.assertGreaterEqual(len(errors), 4)

    def test_repr_never_leaks_raw_api_key(self) -> None:
        secret = "AIzaSySecretKeyShouldNeverAppearInLogs99"
        cfg = AppConfig(google_places_api_key=secret)
        self.assertNotIn(secret, repr(cfg))

    def test_secret_redaction_strips_keys(self) -> None:
        raw = "Request failed for X-Goog-Api-Key: AIzaSySecretKeyShouldNeverAppearInLogs99"
        redacted = redact_secrets(raw)
        self.assertNotIn("AIzaSySecretKeyShouldNeverAppearInLogs99", redacted)
        self.assertIn("[REDACTED", redacted)

    def test_save_local_overrides_persists_provider_and_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(local_config_path=cfg_path)
            cfg.save_local_overrides(
                api_key="AIzaSyTestOverrideKey123456789012345",
                force_mock_mode=True,
                data_provider=PROVIDER_OPENSTREETMAP,
            )
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(data["data_provider"], PROVIDER_OPENSTREETMAP)
            self.assertEqual(
                data["google_places_api_key"],
                "AIzaSyTestOverrideKey123456789012345",
            )
            self.assertTrue(data["force_mock_mode"])


if __name__ == "__main__":
    unittest.main()
