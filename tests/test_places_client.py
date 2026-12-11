"""Tests for Google Places API (New) parsing, pagination, and error handling."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import requests

from app.config import AppConfig
from app.models.lead import WEBSITE_STATUS_MISSING, SearchQuery
from app.services.google_places_client import (
    GooglePlacesClient,
    PlacesAPIError,
    parse_place_to_lead,
)


def _mock_response(status_code: int, json_data: dict) -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.text = str(json_data)
    resp.reason = "Error"
    return resp


class TestGooglePlacesClient(unittest.TestCase):
    def setUp(self) -> None:
        self.config = AppConfig(
            google_places_api_key="AIzaSyTestKeyForUnitTestsOnly1234567890",
            force_mock_mode=False,
            max_retries=2,
            retry_backoff_seconds=0.01,
        )

    def test_parse_place_to_lead_handles_missing_website(self) -> None:
        payload = {
            "id": "ChIJ12345",
            "displayName": {"text": "Café Lontar"},
            "primaryType": "cafe",
            "primaryTypeDisplayName": {"text": "Cafe"},
            "formattedAddress": "Jl. Lontar 12",
            "nationalPhoneNumber": "031-555-0199",
            "rating": 4.6,
            "userRatingCount": 88,
            "googleMapsUri": "https://maps.google.com/?cid=999",
        }
        lead = parse_place_to_lead(payload)
        self.assertEqual(lead.place_id, "ChIJ12345")
        self.assertEqual(lead.display_name, "Café Lontar")
        self.assertFalse(lead.has_website_listed)
        self.assertEqual(lead.website_status, WEBSITE_STATUS_MISSING)

    def test_search_text_paginates_and_respects_max_results(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.side_effect = [
            _mock_response(
                200,
                {
                    "places": [
                        {"id": "p1", "displayName": {"text": "One"}},
                        {"id": "p2", "displayName": {"text": "Two"}},
                    ],
                    "nextPageToken": "tok_2",
                },
            ),
            _mock_response(
                200,
                {
                    "places": [
                        {"id": "p3", "displayName": {"text": "Three"}},
                        {"id": "p4", "displayName": {"text": "Four"}},
                    ],
                },
            ),
        ]
        client = GooglePlacesClient(self.config, session=session, sleep_fn=lambda _: None)
        leads = client.search_text(SearchQuery(location="Austin", max_results=3))
        self.assertEqual([l.place_id for l in leads], ["p1", "p2", "p3"])
        self.assertEqual(client.usage.text_search_requests, 2)

    def test_retries_on_429_rate_limit_with_backoff(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.side_effect = [
            _mock_response(429, {"error": {"message": "Rate limit exceeded"}}),
            _mock_response(200, {"places": [{"id": "p1", "displayName": {"text": "OK"}}]}),
        ]
        sleeps = []
        client = GooglePlacesClient(
            self.config, session=session, sleep_fn=lambda d: sleeps.append(d)
        )
        leads = client.search_text(SearchQuery(location="Austin", max_results=5))
        self.assertEqual(len(leads), 1)
        self.assertEqual(client.usage.retries_performed, 1)
        self.assertEqual(len(sleeps), 1)

    def test_non_retryable_400_raises_immediately(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.return_value = _mock_response(
            400, {"error": {"message": "Invalid field mask"}}
        )
        client = GooglePlacesClient(self.config, session=session, sleep_fn=lambda _: None)
        with self.assertRaises(PlacesAPIError) as ctx:
            client.search_text(SearchQuery(location="Austin"))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertFalse(ctx.exception.retryable)

    def test_get_place_details_fetches_single_place(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.return_value = _mock_response(
            200,
            {
                "id": "ChIJ_det",
                "displayName": {"text": "Detail Biz"},
                "websiteUri": "https://detail.example.com",
            },
        )
        client = GooglePlacesClient(self.config, session=session, sleep_fn=lambda _: None)
        lead = client.get_place_details("ChIJ_det")
        self.assertEqual(lead.display_name, "Detail Biz")
        self.assertTrue(lead.has_website_listed)
        self.assertEqual(client.usage.place_details_requests, 1)


if __name__ == "__main__":
    unittest.main()
