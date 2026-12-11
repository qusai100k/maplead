"""Official OpenStreetMap Overpass API + Nominatim geocoding provider."""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

from app.config import AppConfig
from app.models.lead import OSM_CATEGORY_TAGS, LeadRecord, SearchQuery
from app.services.providers.base import (
    BusinessDataProvider,
    ProviderError,
    ProviderUsage,
)

logger = logging.getLogger("maplead.osm_provider")

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_API_URL = "https://overpass-api.de/api/interpreter"

_COORD_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")
_OSM_ID_RE = re.compile(r"^osm:(node|way|relation)/(\d+)$")

_PRIMARY_TAG_KEYS = ("amenity", "shop", "tourism", "leisure", "healthcare", "craft", "office")


def _try_parse_coordinates(location_text: str) -> Optional[Tuple[float, float]]:
    match = _COORD_RE.match(location_text or "")
    if not match:
        return None
    lat = float(match.group(1))
    lon = float(match.group(2))
    if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
        return lat, lon
    return None


def _assemble_osm_address(tags: Dict[str, Any], fallback_location: str = "") -> str:
    if tags.get("addr:full"):
        return str(tags["addr:full"]).strip()

    street_parts = [
        str(tags.get("addr:housenumber", "")).strip(),
        str(tags.get("addr:street", "")).strip(),
    ]
    street = " ".join(p for p in street_parts if p)

    locality_parts = [
        street,
        str(tags.get("addr:suburb", "")).strip(),
        str(tags.get("addr:city", "")).strip(),
        str(tags.get("addr:state", "")).strip(),
        str(tags.get("addr:postcode", "")).strip(),
    ]
    assembled = ", ".join(p for p in locality_parts if p)
    if assembled:
        return assembled
    return fallback_location.strip()


def _extract_primary_type(tags: Dict[str, Any]) -> Tuple[str, str]:
    for key in _PRIMARY_TAG_KEYS:
        val = str(tags.get(key) or "").strip()
        if val and val != "yes":
            return val, val.replace("_", " ").title()
    return "local_business", "Local Business"


def parse_osm_element_to_lead(
    element: Dict[str, Any],
    fallback_location: str = "",
) -> Optional[LeadRecord]:
    """Convert an Overpass API element (node/way/relation) into a LeadRecord."""
    el_type = str(element.get("type") or "").strip()
    el_id = element.get("id")
    tags: Dict[str, Any] = element.get("tags") or {}

    if not el_type or el_id is None:
        return None

    name = str(tags.get("name") or tags.get("brand") or "").strip()
    if not name:
        return None

    lat = element.get("lat")
    lon = element.get("lon")
    if (lat is None or lon is None) and isinstance(element.get("center"), dict):
        lat = element["center"].get("lat")
        lon = element["center"].get("lon")

    lat_val = float(lat) if lat is not None else None
    lon_val = float(lon) if lon is not None else None

    phone = str(
        tags.get("phone")
        or tags.get("contact:phone")
        or tags.get("mobile")
        or tags.get("contact:mobile")
        or ""
    ).strip()

    website = str(
        tags.get("website")
        or tags.get("contact:website")
        or tags.get("url")
        or ""
    ).strip()

    primary_type, primary_type_display = _extract_primary_type(tags)
    osm_url = f"https://www.openstreetmap.org/{el_type}/{el_id}"

    return LeadRecord(
        place_id=f"osm:{el_type}/{el_id}",
        display_name=name,
        primary_type=primary_type,
        primary_type_display_name=primary_type_display,
        formatted_address=_assemble_osm_address(tags, fallback_location=fallback_location),
        national_phone_number=phone,
        rating=None,
        user_rating_count=None,
        website_uri=website,
        google_maps_uri=osm_url,
        latitude=lat_val,
        longitude=lon_val,
        source="OpenStreetMap (Overpass API)",
    )


class OpenStreetMapProvider(BusinessDataProvider):
    """Official OpenStreetMap Overpass API + Nominatim geocoding provider."""

    provider_id = "openstreetmap"
    display_name = "OpenStreetMap (Overpass API)"
    requires_api_key = False

    def __init__(
        self,
        config: AppConfig,
        session: Optional[requests.Session] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.config = config
        self.session = session or requests.Session()
        self._sleep = sleep_fn
        self._clock = clock_fn
        self.usage = ProviderUsage()
        self._last_request_ts: float = 0.0
        self._geocode_cache: Dict[str, Tuple[float, Tuple[float, float]]] = {}
        self._query_cache: Dict[str, Tuple[float, List[LeadRecord]]] = {}

    def _respect_rate_limit(self) -> None:
        min_interval = max(0.0, float(self.config.osm_rate_limit_seconds))
        if min_interval <= 0.0 or self._last_request_ts <= 0.0:
            self._last_request_ts = self._clock()
            return
        elapsed = self._clock() - self._last_request_ts
        if elapsed < min_interval:
            self._sleep(min_interval - elapsed)
        self._last_request_ts = self._clock()

    def _headers(self) -> Dict[str, str]:
        return {
            "User-Agent": self.config.osm_user_agent,
            "Accept": "application/json",
        }

    def _request_json_with_backoff(
        self,
        method: str,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> Any:
        max_attempts = self.config.max_retries + 1
        last_error: Optional[ProviderError] = None

        for attempt in range(max_attempts):
            self._respect_rate_limit()
            try:
                logger.info(
                    "OSM %s %s (attempt %d/%d)",
                    method,
                    url,
                    attempt + 1,
                    max_attempts,
                )
                resp = self.session.request(
                    method=method,
                    url=url,
                    headers=self._headers(),
                    params=params,
                    data=data,
                    timeout=self.config.request_timeout_seconds,
                )
                self.usage.last_status_code = resp.status_code

                if resp.status_code == 200:
                    return resp.json()

                retryable = resp.status_code in (429, 502, 503, 504) or (
                    500 <= resp.status_code < 600
                )
                last_error = ProviderError(
                    f"OpenStreetMap API error ({resp.status_code}): {resp.text[:240]}",
                    status_code=resp.status_code,
                    retryable=retryable,
                )
                if retryable and attempt < max_attempts - 1:
                    delay = self.config.retry_backoff_seconds * (2**attempt)
                    self.usage.retries_performed += 1
                    logger.warning(
                        "Retryable OSM status %d; backing off %.2fs",
                        resp.status_code,
                        delay,
                    )
                    self._sleep(delay)
                    continue
                raise last_error
            except requests.RequestException as exc:
                last_error = ProviderError(
                    f"Network error contacting OpenStreetMap: {exc}",
                    status_code=None,
                    retryable=True,
                )
                if attempt < max_attempts - 1:
                    delay = self.config.retry_backoff_seconds * (2**attempt)
                    self.usage.retries_performed += 1
                    logger.warning(
                        "Network error on OSM call; backing off %.2fs",
                        delay,
                    )
                    self._sleep(delay)
                    continue
                raise last_error from exc

        assert last_error is not None
        raise last_error

    def geocode_location(self, location: str) -> Tuple[float, float]:
        """Resolve a city/area name or 'lat,lon' string into (latitude, longitude)."""
        coords = _try_parse_coordinates(location)
        if coords is not None:
            return coords

        clean = location.strip()
        if not clean:
            raise ProviderError("Please enter a city, area, or lat,lon coordinates.")

        cache_key = clean.lower()
        now = self._clock()
        cached = self._geocode_cache.get(cache_key)
        if cached and (now - cached[0]) <= self.config.osm_cache_ttl_seconds:
            self.usage.cache_hits += 1
            return cached[1]

        payload = self._request_json_with_backoff(
            method="GET",
            url=NOMINATIM_SEARCH_URL,
            params={"q": clean, "format": "jsonv2", "limit": 1},
        )
        if not isinstance(payload, list) or not payload:
            raise ProviderError(
                f"Could not find location '{clean}' in OpenStreetMap Nominatim."
            )

        first = payload[0]
        lat = float(first["lat"])
        lon = float(first["lon"])
        self._geocode_cache[cache_key] = (now, (lat, lon))
        return lat, lon

    @staticmethod
    def build_overpass_query(
        lat: float,
        lon: float,
        radius_meters: int,
        category: str,
        keyword: str,
        max_results: int,
    ) -> str:
        """Build an Overpass QL query for nodes, ways, and relations around (lat, lon)."""
        radius = min(max(int(radius_meters or 5000), 250), 50000)
        tag_filters = OSM_CATEGORY_TAGS.get(
            category, OSM_CATEGORY_TAGS["All Business Categories"]
        )

        # Escape regex special characters in keyword safely
        kw_clean = keyword.strip()
        kw_regex = re.escape(kw_clean) if kw_clean else ""

        clauses: List[str] = []
        for key, val_pattern in tag_filters:
            if val_pattern == ".*":
                base_filter = f'["{key}"]'
            elif "|" in val_pattern or ".*" in val_pattern:
                base_filter = f'["{key}"~"^({val_pattern})$"]'
            else:
                base_filter = f'["{key}"="{val_pattern}"]'

            if kw_regex:
                clauses.append(
                    f'nwr(around:{radius},{lat:.6f},{lon:.6f}){base_filter}["name"~"{kw_regex}",i];'
                )
            else:
                clauses.append(
                    f'nwr(around:{radius},{lat:.6f},{lon:.6f}){base_filter}["name"];'
                )

        # Fetch up to max_results * 2 elements to account for deduplication/unnamed filtering
        limit = max(20, min(max_results * 2, 120))
        body = "\n  ".join(clauses)
        return (
            f"[out:json][timeout:25];\n"
            f"(\n  {body}\n);\n"
            f"out center tags {limit};"
        )

    def search_text(
        self,
        query: SearchQuery,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[LeadRecord]:
        cache_key = (
            f"{query.location.strip().lower()}|{query.category}|"
            f"{query.keyword.strip().lower()}|{query.radius_meters}|{query.max_results}"
        )
        now = self._clock()
        cached = self._query_cache.get(cache_key)
        if cached and (now - cached[0]) <= self.config.osm_cache_ttl_seconds:
            self.usage.cache_hits += 1
            leads = [LeadRecord(**{**l.__dict__}) for l in cached[1]]
            if progress_callback:
                progress_callback(len(leads), max(1, len(leads)))
            return leads

        lat, lon = self.geocode_location(query.location or query.keyword)
        overpass_ql = self.build_overpass_query(
            lat=lat,
            lon=lon,
            radius_meters=query.radius_meters or 5000,
            category=query.category,
            keyword=query.keyword,
            max_results=query.max_results,
        )

        self.usage.search_requests += 1
        data = self._request_json_with_backoff(
            method="POST",
            url=OVERPASS_API_URL,
            data={"data": overpass_ql},
        )

        elements = data.get("elements") or []
        results: List[LeadRecord] = []
        seen_ids: set[str] = set()
        target_max = max(1, min(query.max_results, 60))

        for el in elements:
            lead = parse_osm_element_to_lead(el, fallback_location=query.location.strip())
            if lead and lead.place_id not in seen_ids:
                seen_ids.add(lead.place_id)
                results.append(lead)
                if len(results) >= target_max:
                    break

        if progress_callback:
            progress_callback(len(results), max(1, len(results)))

        self._query_cache[cache_key] = (now, results)
        return [LeadRecord(**{**l.__dict__}) for l in results]

    def get_place_details(self, place_id: str) -> Optional[LeadRecord]:
        match = _OSM_ID_RE.match(place_id.strip())
        if not match:
            raise ProviderError(
                f"Invalid OpenStreetMap identifier '{place_id}'. Expected 'osm:node/123'."
            )
        el_type, el_id = match.group(1), match.group(2)
        ql = f"[out:json][timeout:15];\n{el_type}({el_id});\nout center tags;"

        self.usage.detail_requests += 1
        data = self._request_json_with_backoff(
            method="POST",
            url=OVERPASS_API_URL,
            data={"data": ql},
        )
        elements = data.get("elements") or []
        if not elements:
            return None
        return parse_osm_element_to_lead(elements[0])

    def get_usage_summary(self) -> str:
        return (
            f"OSM Overpass: {self.usage.search_requests} searches | "
            f"{self.usage.detail_requests} details | "
            f"{self.usage.cache_hits} cache hits | "
            f"{self.usage.retries_performed} retries"
        )
