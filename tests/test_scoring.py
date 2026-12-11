"""Tests for the transparent 0-100 lead scoring engine and website classification."""

from __future__ import annotations

import unittest

from app.models.lead import (
    WEBSITE_STATUS_MISSING,
    WEBSITE_STATUS_MISSING_OSM,
    WEBSITE_STATUS_PRESENT,
    LeadRecord,
)
from app.models.scoring_config import ScoringConfig
from app.services.scoring_engine import LeadScoringEngine


class TestLeadScoringEngine(unittest.TestCase):
    def test_missing_website_classification_osm_and_google(self) -> None:
        no_web_osm = LeadRecord(
            place_id="osm:node/1",
            display_name="Local Cafe",
            website_uri="",
            source="OpenStreetMap (Overpass API)",
        )
        no_web_google = LeadRecord(
            place_id="ChIJ1",
            display_name="Google Cafe",
            website_uri="",
            source="Google Places API (New)",
        )
        has_web = LeadRecord(
            place_id="osm:node/2",
            display_name="Other Cafe",
            website_uri="https://example.com",
        )
        self.assertEqual(no_web_osm.website_status, WEBSITE_STATUS_MISSING_OSM)
        self.assertEqual(no_web_google.website_status, WEBSITE_STATUS_MISSING)
        self.assertEqual(has_web.website_status, WEBSITE_STATUS_PRESENT)

    def test_ideal_lead_without_website_scores_100(self) -> None:
        engine = LeadScoringEngine()
        lead = LeadRecord(
            place_id="p_ideal",
            display_name="Kopi Nusantara",
            primary_type="cafe",
            primary_type_display_name="Cafe",
            formatted_address="Jl. Darmo 10",
            national_phone_number="+62 31 5550101",
            rating=4.8,
            user_rating_count=120,
            website_uri="",
            google_maps_uri="https://maps.google.com/?cid=1",
        )
        score, breakdown = engine.score_lead(lead)
        self.assertEqual(score, 100)
        self.assertEqual(len(breakdown), 6)
        self.assertEqual(sum(f.points for f in breakdown), 100)

    def test_lead_with_website_loses_no_website_points(self) -> None:
        engine = LeadScoringEngine()
        lead = LeadRecord(
            place_id="p_web",
            display_name="Kopi Nusantara",
            primary_type="cafe",
            formatted_address="Jl. Darmo 10",
            national_phone_number="+62 31 5550101",
            rating=4.8,
            user_rating_count=120,
            website_uri="https://kopi.example.com",
            google_maps_uri="https://maps.google.com/?cid=1",
        )
        score, _ = engine.score_lead(lead)
        self.assertEqual(score, 65)

    def test_custom_scoring_weights_are_respected(self) -> None:
        cfg = ScoringConfig(
            no_website_weight=50,
            rating_weight=10,
            review_count_weight=10,
            phone_available_weight=10,
            independent_indicator_weight=10,
            data_completeness_weight=10,
        )
        self.assertEqual(cfg.validate(), [])
        engine = LeadScoringEngine(cfg)
        lead = LeadRecord(
            place_id="p_custom",
            display_name="Local Barber",
            primary_type="barber_shop",
            website_uri="",
        )
        score, _ = engine.score_lead(lead)
        self.assertGreaterEqual(score, 50)

    def test_chain_indicator_receives_zero_local_points(self) -> None:
        engine = LeadScoringEngine()
        lead = LeadRecord(
            place_id="p_chain",
            display_name="Starbucks Reserve",
            primary_type="cafe",
            website_uri="",
        )
        _, breakdown = engine.score_lead(lead)
        local_factor = next(f for f in breakdown if f.name == "Local Business Indicators")
        self.assertEqual(local_factor.points, 0)


if __name__ == "__main__":
    unittest.main()
