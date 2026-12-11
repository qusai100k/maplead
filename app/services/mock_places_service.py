"""Deterministic mock Places service for offline development and UI testing."""

from __future__ import annotations

import re
from typing import Callable, List, Optional

from app.models.lead import BUSINESS_CATEGORIES, LeadRecord, SearchQuery

_MOCK_CATALOG: List[dict] = [
    {
        "place_id": "mock_place_001",
        "display_name": "Kopi Nusantara Roastery",
        "primary_type": "cafe",
        "primary_type_display_name": "Cafe",
        "formatted_address": "Jl. Darmo Permai No. 42",
        "national_phone_number": "+62 31 5550101",
        "rating": 4.7,
        "user_rating_count": 148,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10001",
        "keywords": "coffee shop espresso latte roastery cafe",
    },
    {
        "place_id": "mock_place_002",
        "display_name": "Barber & Blade Studio",
        "primary_type": "barber_shop",
        "primary_type_display_name": "Barber Shop",
        "formatted_address": "Jl. Tunjungan No. 18",
        "national_phone_number": "+62 31 5550102",
        "rating": 4.8,
        "user_rating_count": 92,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10002",
        "keywords": "barbershop haircut shave grooming men salon",
    },
    {
        "place_id": "mock_place_003",
        "display_name": "Warung Bakmi Sentosa",
        "primary_type": "restaurant",
        "primary_type_display_name": "Restaurant",
        "formatted_address": "Jl. Basuki Rahmat No. 77",
        "national_phone_number": "+62 31 5550103",
        "rating": 4.5,
        "user_rating_count": 310,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10003",
        "keywords": "food dining noodles lunch dinner restaurant",
    },
    {
        "place_id": "mock_place_004",
        "display_name": "Aura Glow Beauty Lounge",
        "primary_type": "beauty_salon",
        "primary_type_display_name": "Beauty Salon",
        "formatted_address": "Jl. HR Muhammad No. 115",
        "national_phone_number": "+62 31 5550104",
        "rating": 4.6,
        "user_rating_count": 64,
        "website_uri": "https://auraglow.example.com",
        "google_maps_uri": "https://maps.google.com/?cid=10004",
        "keywords": "beauty salon skincare spa nails hair",
    },
    {
        "place_id": "mock_place_005",
        "display_name": "Dental Care Harmoni",
        "primary_type": "dental_clinic",
        "primary_type_display_name": "Dental Clinic",
        "formatted_address": "Jl. Mayjen Sungkono No. 29",
        "national_phone_number": "+62 31 5550105",
        "rating": 4.9,
        "user_rating_count": 53,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10005",
        "keywords": "dentist teeth orthodontist dental implants clinic",
    },
    {
        "place_id": "mock_place_006",
        "display_name": "IronPeak Fitness Club",
        "primary_type": "gym",
        "primary_type_display_name": "Gym",
        "formatted_address": "Jl. Raya Gubeng No. 88",
        "national_phone_number": "+62 31 5550106",
        "rating": 4.3,
        "user_rating_count": 185,
        "website_uri": "https://ironpeak.example.com",
        "google_maps_uri": "https://maps.google.com/?cid=10006",
        "keywords": "gym fitness workout training crossfit",
    },
    {
        "place_id": "mock_place_007",
        "display_name": "Bengkel Motor Jaya Abadi",
        "primary_type": "car_repair",
        "primary_type_display_name": "Auto Repair Shop",
        "formatted_address": "Jl. Ahmad Yani No. 204",
        "national_phone_number": "+62 31 5550107",
        "rating": 4.4,
        "user_rating_count": 41,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10007",
        "keywords": "auto automotive car repair mechanic garage service",
    },
    {
        "place_id": "mock_place_008",
        "display_name": "BrightMinds Coding & English",
        "primary_type": "school",
        "primary_type_display_name": "Education Center",
        "formatted_address": "Jl. Diponegoro No. 61",
        "national_phone_number": "+62 31 5550108",
        "rating": 4.7,
        "user_rating_count": 37,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10008",
        "keywords": "education school tutoring course academy training",
    },
    {
        "place_id": "mock_place_009",
        "display_name": "Boutique Hotel Pelangi",
        "primary_type": "hotel",
        "primary_type_display_name": "Hotel",
        "formatted_address": "Jl. Pemuda No. 14",
        "national_phone_number": "+62 31 5550109",
        "rating": 4.2,
        "user_rating_count": 420,
        "website_uri": "https://hotelpelangi.example.com",
        "google_maps_uri": "https://maps.google.com/?cid=10009",
        "keywords": "hotel lodging resort stay accommodation",
    },
    {
        "place_id": "mock_place_010",
        "display_name": "Klinik Sehat Mandiri",
        "primary_type": "medical_clinic",
        "primary_type_display_name": "Medical Clinic",
        "formatted_address": "Jl. Kertajaya No. 95",
        "national_phone_number": "",
        "rating": 4.1,
        "user_rating_count": 28,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10010",
        "keywords": "medical clinic doctor health healthcare",
    },
    {
        "place_id": "mock_place_011",
        "display_name": "Toko Sepatu Craftwork",
        "primary_type": "store",
        "primary_type_display_name": "Retail Store",
        "formatted_address": "Jl. Blauran No. 33",
        "national_phone_number": "+62 31 5550111",
        "rating": 4.6,
        "user_rating_count": 76,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10011",
        "keywords": "retail store shop shoes fashion boutique",
    },
    {
        "place_id": "mock_place_012",
        "display_name": "Bistro Taman Kota",
        "primary_type": "restaurant",
        "primary_type_display_name": "Restaurant",
        "formatted_address": "Jl. Sumatera No. 50",
        "national_phone_number": "+62 31 5550112",
        "rating": 3.9,
        "user_rating_count": 19,
        "website_uri": "",
        "google_maps_uri": "https://maps.google.com/?cid=10012",
        "keywords": "restaurant bistro food dinner cafe",
    },
]


class MockPlacesService:
    """Provides realistic mock business records when no API key is configured."""

    def __init__(self) -> None:
        self.search_calls: int = 0

    def search_text(
        self,
        query: SearchQuery,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[LeadRecord]:
        self.search_calls += 1
        target_type = BUSINESS_CATEGORIES.get(query.category)
        kw = query.keyword.strip().lower()
        kw_tokens = [tok for tok in re.split(r"\s+", kw) if tok]
        loc = query.location.strip() or "Sample City"

        matched: List[LeadRecord] = []
        for item in _MOCK_CATALOG:
            if target_type and item["primary_type"] != target_type:
                continue
            if kw_tokens:
                haystack = " ".join(
                    [
                        item["display_name"],
                        item["primary_type"],
                        item["primary_type_display_name"],
                        item["formatted_address"],
                        loc,
                        item.get("keywords", ""),
                    ]
                ).lower()
                if not any(tok in haystack for tok in kw_tokens):
                    continue
            matched.append(
                LeadRecord(
                    place_id=item["place_id"],
                    display_name=item["display_name"],
                    primary_type=item["primary_type"],
                    primary_type_display_name=item["primary_type_display_name"],
                    formatted_address=f"{item['formatted_address']}, {loc}",
                    national_phone_number=item["national_phone_number"],
                    rating=item["rating"],
                    user_rating_count=item["user_rating_count"],
                    website_uri=item["website_uri"],
                    google_maps_uri=item["google_maps_uri"],
                    source="Mock Data (No API Key)",
                )
            )
            if len(matched) >= query.max_results:
                break

        if progress_callback:
            progress_callback(len(matched), max(1, len(matched)))
        return matched

    def get_place_details(self, place_id: str) -> Optional[LeadRecord]:
        for item in _MOCK_CATALOG:
            if item["place_id"] == place_id:
                return LeadRecord(
                    place_id=item["place_id"],
                    display_name=item["display_name"],
                    primary_type=item["primary_type"],
                    primary_type_display_name=item["primary_type_display_name"],
                    formatted_address=item["formatted_address"],
                    national_phone_number=item["national_phone_number"],
                    rating=item["rating"],
                    user_rating_count=item["user_rating_count"],
                    website_uri=item["website_uri"],
                    google_maps_uri=item["google_maps_uri"],
                    source="Mock Data (No API Key)",
                )
        return None
