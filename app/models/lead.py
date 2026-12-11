"""Core domain models for business leads, categories, and search queries."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

WEBSITE_STATUS_MISSING = "No website listed on Google"
WEBSITE_STATUS_MISSING_OSM = "No website listed in OpenStreetMap"
WEBSITE_STATUS_PRESENT = "Website listed"

CONTACT_STATUSES = (
    "New",
    "Contacted",
    "Interested",
    "Not Interested",
)

# Maps UI category labels to Google Places API (New) includedType values (None = all/keyword)
BUSINESS_CATEGORIES: Dict[str, Optional[str]] = {
    "All Business Categories": None,
    "Restaurants": "restaurant",
    "Cafés & Coffee Shops": "cafe",
    "Barbershops": "barber_shop",
    "Beauty Salons": "beauty_salon",
    "Hotels": "hotel",
    "Gyms": "gym",
    "Dental Clinics": "dental_clinic",
    "Medical Clinics": "medical_clinic",
    "Retail Stores": "store",
    "Automotive Services": "car_repair",
    "Education Centers": "school",
    "Other Local Businesses": None,
}

# Maps UI category labels to OpenStreetMap Overpass tag filters (key, value or regex)
OSM_CATEGORY_TAGS: Dict[str, List[Tuple[str, str]]] = {
    "All Business Categories": [
        ("amenity", "restaurant|cafe|fast_food|bar|dentist|clinic|doctors|pharmacy|school|college|car_wash|bank"),
        ("shop", ".*"),
        ("tourism", "hotel|guest_house|hostel|motel"),
        ("leisure", "fitness_centre|sports_centre"),
        ("craft", ".*"),
    ],
    "Restaurants": [("amenity", "restaurant|fast_food|food_court")],
    "Cafés & Coffee Shops": [("amenity", "cafe"), ("shop", "coffee")],
    "Barbershops": [("shop", "hairdresser"), ("amenity", "barber")],
    "Beauty Salons": [("shop", "beauty|hairdresser|cosmetics")],
    "Hotels": [("tourism", "hotel|guest_house|hostel|motel")],
    "Gyms": [("leisure", "fitness_centre|sports_centre")],
    "Dental Clinics": [("amenity", "dentist"), ("healthcare", "dentist")],
    "Medical Clinics": [("amenity", "clinic|doctors|hospital"), ("healthcare", "clinic|doctor")],
    "Retail Stores": [("shop", ".*")],
    "Automotive Services": [("shop", "car_repair|car|tyres|motorcycle_repair"), ("amenity", "car_wash|car_repair")],
    "Education Centers": [("amenity", "school|college|language_school|training")],
    "Other Local Businesses": [
        ("office", ".*"),
        ("craft", ".*"),
        ("shop", ".*"),
    ],
}


@dataclass
class ScoreFactor:
    """Single transparent component of a lead's 0-100 score."""

    name: str
    points: int
    max_points: int
    reason: str


@dataclass
class SearchQuery:
    """Parameters for a business discovery search across any provider."""

    location: str
    category: str = "All Business Categories"
    keyword: str = ""
    radius_meters: Optional[int] = 5000
    max_results: int = 20

    def build_text_query(self) -> str:
        """Build a clean text query for text-based search providers."""
        parts: List[str] = []
        kw = self.keyword.strip()
        if kw:
            parts.append(kw)
        elif self.category and self.category not in (
            "All Business Categories",
            "Other Local Businesses",
        ):
            parts.append(self.category)
        else:
            parts.append("local businesses")

        loc = self.location.strip()
        if loc:
            parts.append(f"in {loc}")
        return " ".join(parts)

    @property
    def included_type(self) -> Optional[str]:
        return BUSINESS_CATEGORIES.get(self.category)


@dataclass
class LeadRecord:
    """Represents a discovered business lead combined with local CRM metadata."""

    place_id: str
    display_name: str
    primary_type: str = ""
    primary_type_display_name: str = ""
    formatted_address: str = ""
    national_phone_number: str = ""
    rating: Optional[float] = None
    user_rating_count: Optional[int] = None
    website_uri: str = ""
    google_maps_uri: str = ""
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source: str = "OpenStreetMap (Overpass API)"

    # Scoring
    lead_score: int = 0
    score_breakdown: List[ScoreFactor] = field(default_factory=list)

    # Local CRM fields (persisted in SQLite)
    is_saved: bool = False
    contact_status: str = "New"
    notes: str = ""
    tags: List[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""

    @property
    def has_website_listed(self) -> bool:
        return bool(self.website_uri and self.website_uri.strip())

    @property
    def website_status(self) -> str:
        if self.has_website_listed:
            return WEBSITE_STATUS_PRESENT
        if "openstreetmap" in self.source.lower() or "overpass" in self.source.lower():
            return WEBSITE_STATUS_MISSING_OSM
        return WEBSITE_STATUS_MISSING

    @property
    def map_url(self) -> str:
        if self.google_maps_uri:
            return self.google_maps_uri
        if self.latitude is not None and self.longitude is not None:
            return f"https://www.openstreetmap.org/?mlat={self.latitude:.6f}&mlon={self.longitude:.6f}#map=18/{self.latitude:.6f}/{self.longitude:.6f}"
        return ""

    @property
    def coordinates_text(self) -> str:
        if self.latitude is not None and self.longitude is not None:
            return f"{self.latitude:.5f}, {self.longitude:.5f}"
        return ""

    @property
    def category_label(self) -> str:
        if self.primary_type_display_name:
            return self.primary_type_display_name
        if self.primary_type:
            return self.primary_type.replace("_", " ").title()
        return "Local Business"
