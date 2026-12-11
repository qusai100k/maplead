"""End-to-end integration tests for provider routing and mock search workflows."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.config import (
    PROVIDER_GOOGLE_PLACES,
    PROVIDER_OPENSTREETMAP,
    AppConfig,
)
from app.database.db_manager import DatabaseManager
from app.models.lead import BUSINESS_CATEGORIES, SearchQuery
from app.services.csv_exporter import export_leads_to_csv
from app.services.mock_places_service import MockPlacesService
from app.services.scoring_engine import LeadScoringEngine


class TestMockWorkflowIntegration(unittest.TestCase):
    def test_empty_api_key_defaults_to_openstreetmap_not_mock(self) -> None:
        cfg = AppConfig(google_places_api_key="", force_mock_mode=False)
        self.assertEqual(cfg.effective_provider, PROVIDER_OPENSTREETMAP)
        self.assertFalse(cfg.is_mock_mode)

    def test_google_provider_with_empty_key_activates_mock_mode(self) -> None:
        cfg = AppConfig(
            data_provider=PROVIDER_GOOGLE_PLACES,
            google_places_api_key="",
            force_mock_mode=False,
        )
        self.assertTrue(cfg.is_mock_mode)

    def test_force_mock_mode_overrides_present_api_key(self) -> None:
        cfg = AppConfig(
            data_provider=PROVIDER_GOOGLE_PLACES,
            google_places_api_key="AIzaSyTestKeyForUnitTestsOnly1234567890",
            force_mock_mode=True,
        )
        self.assertTrue(cfg.is_mock_mode)

    def test_searches_across_all_categories_and_locations(self) -> None:
        mock = MockPlacesService()
        locations = ["Surabaya", "Austin, TX", "Jakarta"]
        for loc in locations:
            for category in BUSINESS_CATEGORIES:
                leads = mock.search_text(
                    SearchQuery(location=loc, category=category, max_results=20)
                )
                self.assertGreater(
                    len(leads),
                    0,
                    f"Expected mock results for location={loc!r}, category={category!r}",
                )
                self.assertTrue(all(loc in l.formatted_address for l in leads))

    def test_keyword_searches_match_common_english_terms(self) -> None:
        mock = MockPlacesService()
        cases = [
            ("coffee", "Kopi Nusantara Roastery"),
            ("coffee shop", "Kopi Nusantara Roastery"),
            ("dentist", "Dental Care Harmoni"),
            ("haircut", "Barber & Blade Studio"),
            ("mechanic", "Bengkel Motor Jaya Abadi"),
        ]
        for kw, expected_name in cases:
            leads = mock.search_text(
                SearchQuery(
                    location="Austin, TX",
                    category="All Business Categories",
                    keyword=kw,
                    max_results=20,
                )
            )
            names = [l.display_name for l in leads]
            self.assertIn(
                expected_name,
                names,
                f"Expected {expected_name!r} for keyword={kw!r}, got {names}",
            )

    def test_mock_search_score_save_export(self) -> None:
        mock = MockPlacesService()
        scorer = LeadScoringEngine()
        db = DatabaseManager(Path(":memory:"))
        try:
            query = SearchQuery(
                location="Surabaya",
                category="All Business Categories",
                max_results=10,
            )
            leads = mock.search_text(query)
            self.assertEqual(len(leads), 10)

            scorer.score_batch(leads)
            self.assertTrue(all(0 <= l.lead_score <= 100 for l in leads))

            no_website_leads = [l for l in leads if not l.has_website_listed]
            self.assertGreater(len(no_website_leads), 0)

            target = no_website_leads[0]
            target.contact_status = "Interested"
            target.notes = "High-priority mock prospect"
            db.save_lead(target)
            db.record_search_history(
                location=query.location,
                category=query.category,
                keyword=query.keyword,
                radius_meters=query.radius_meters,
                leads=leads,
                is_mock=True,
            )

            with tempfile.TemporaryDirectory() as tmp:
                csv_path = Path(tmp) / "export.csv"
                written = export_leads_to_csv(no_website_leads, csv_path)
                self.assertEqual(written, len(no_website_leads))
                self.assertTrue(csv_path.exists())
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
