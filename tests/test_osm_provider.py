"""Tests for OpenStreetMap Overpass API + Nominatim provider."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import requests

from app.config import PROVIDER_OPENSTREETMAP, AppConfig
from app.models.lead import (
    WEBSITE_STATUS_MISSING_OSM,
    WEBSITE_STATUS_PRESENT,
    SearchQuery,
)
from app.services.providers.base import ProviderError
from app.services.providers.osm_overpass_provider import (
    OpenStreetMapProvider,
    parse_osm_element_to_lead,
)


def _mock_resp(status_code: int, json_payload) -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.json.return_value = json_payload
    resp.text = str(json_payload)
    return resp


class TestOpenStreetMapProvider(unittest.TestCase):
    def setUp(self) -> None:
        self.config = AppConfig(
            data_provider=PROVIDER_OPENSTREETMAP,
            max_retries=2,
            retry_backoff_seconds=0.01,
            osm_rate_limit_seconds=0.0,
            osm_cache_ttl_seconds=300,
        )

    def test_parse_node_without_website_labels_osm(self) -> None:
        el = {
            "type": "node",
            "id": 123456789,
            "lat": -7.2575,
            "lon": 112.7521,
            "tags": {
                "name": "Kedai Kopi Pagi",
                "amenity": "cafe",
                "addr:street": "Jl. Tunjungan",
                "addr:housenumber": "12",
                "addr:city": "Surabaya",
                "phone": "+62 31 5551234",
            },
        }
        lead = parse_osm_element_to_lead(el)
        self.assertIsNotNone(lead)
        assert lead is not None
        self.assertEqual(lead.place_id, "osm:node/123456789")
        self.assertEqual(lead.website_status, WEBSITE_STATUS_MISSING_OSM)
        self.assertEqual(lead.coordinates_text, "-7.25750, 112.75210")
        self.assertEqual(lead.map_url, "https://www.openstreetmap.org/node/123456789")
        self.assertIn("12 Jl. Tunjungan", lead.formatted_address)

    def test_parse_way_with_center_and_website(self) -> None:
        el = {
            "type": "way",
            "id": 987654,
            "center": {"lat": 30.2672, "lon": -97.7431},
            "tags": {
                "name": "Austin Gym",
                "leisure": "fitness_centre",
                "contact:website": "https://austingym.example.com",
            },
        }
        lead = parse_osm_element_to_lead(el, fallback_location="Austin, TX")
        self.assertIsNotNone(lead)
        assert lead is not None
        self.assertEqual(lead.place_id, "osm:way/987654")
        self.assertEqual(lead.website_status, WEBSITE_STATUS_PRESENT)
        self.assertEqual(lead.formatted_address, "Austin, TX")

    def test_search_geocodes_queries_overpass_and_caches(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.side_effect = [
            _mock_resp(200, [{"lat": "-7.2575", "lon": "112.7521"}]),
            _mock_resp(
                200,
                {
                    "elements": [
                        {
                            "type": "node",
                            "id": 101,
                            "lat": -7.257,
                            "lon": 112.752,
                            "tags": {"name": "Warung Maju", "amenity": "restaurant"},
                        },
                        {
                            "type": "node",
                            "id": 102,
                            "lat": -7.258,
                            "lon": 112.753,
                            "tags": {
                                "name": "Bistro Dua",
                                "amenity": "restaurant",
                                "website": "https://bistrodua.example.com",
                            },
                        },
                    ]
                },
            ),
        ]
        clock_now = [100.0]
        provider = OpenStreetMapProvider(
            self.config,
            session=session,
            sleep_fn=lambda _: None,
            clock_fn=lambda: clock_now[0],
        )

        q = SearchQuery(location="Surabaya", category="Restaurants", max_results=10)
        leads = provider.search_text(q)
        self.assertEqual(len(leads), 2)
        self.assertEqual(leads[0].website_status, WEBSITE_STATUS_MISSING_OSM)
        self.assertEqual(leads[1].website_status, WEBSITE_STATUS_PRESENT)
        self.assertEqual(provider.usage.search_requests, 1)

        # Second identical search within TTL hits cache (no extra HTTP call)
        cached_leads = provider.search_text(q)
        self.assertEqual(len(cached_leads), 2)
        self.assertEqual(provider.usage.cache_hits, 1)
        self.assertEqual(session.request.call_count, 2)

    def test_retries_on_overpass_504_with_backoff(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.side_effect = [
            _mock_resp(504, {"remark": "timeout"}),
            _mock_resp(
                200,
                {
                    "elements": [
                        {
                            "type": "node",
                            "id": 55,
                            "lat": -7.25,
                            "lon": 112.75,
                            "tags": {"name": "Cafe Retry", "amenity": "cafe"},
                        }
                    ]
                },
            ),
        ]
        sleeps = []
        provider = OpenStreetMapProvider(
            self.config,
            session=session,
            sleep_fn=lambda d: sleeps.append(d),
        )
        # Use direct coordinates to skip Nominatim call
        leads = provider.search_text(
            SearchQuery(location="-7.25, 112.75", category="Cafés & Coffee Shops")
        )
        self.assertEqual(len(leads), 1)
        self.assertEqual(provider.usage.retries_performed, 1)
        self.assertEqual(len(sleeps), 1)

    def test_get_place_details_fetches_osm_element(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.return_value = _mock_resp(
            200,
            {
                "elements": [
                    {
                        "type": "node",
                        "id": 777,
                        "lat": -7.25,
                        "lon": 112.75,
                        "tags": {"name": "Fresh Barber", "shop": "hairdresser"},
                    }
                ]
            },
        )
        provider = OpenStreetMapProvider(
            self.config, session=session, sleep_fn=lambda _: None
        )
        lead = provider.get_place_details("osm:node/777")
        self.assertIsNotNone(lead)
        assert lead is not None
        self.assertEqual(lead.display_name, "Fresh Barber")
        self.assertEqual(provider.usage.detail_requests, 1)

    def test_unknown_location_raises_provider_error(self) -> None:
        session = MagicMock(spec=requests.Session)
        session.request.return_value = _mock_resp(200, [])
        provider = OpenStreetMapProvider(
            self.config, session=session, sleep_fn=lambda _: None
        )
        with self.assertRaises(ProviderError):
            provider.search_text(SearchQuery(location="NonExistentCityXYZ123"))


    def test_build_overpass_query_uses_exact_and_regex_operators(self) -> None:
        ql_cafe = OpenStreetMapProvider.build_overpass_query(
            lat=-6.966667,
            lon=110.416664,
            radius_meters=5000,
            category="Cafés & Coffee Shops",
            keyword="kopi",
            max_results=20,
        )
        self.assertIn('["amenity"="cafe"]', ql_cafe)
        self.assertIn('["name"~"kopi",i]', ql_cafe)
        self.assertNotIn('="^(cafe)$"', ql_cafe)

        ql_rest = OpenStreetMapProvider.build_overpass_query(
            lat=-6.966667,
            lon=110.416664,
            radius_meters=5000,
            category="Restaurants",
            keyword="",
            max_results=20,
        )
        self.assertIn('["amenity"~"^(restaurant|fast_food|food_court)$"]', ql_rest)

if __name__ == "__main__":
    unittest.main()
