"""Official Google Places API (New) client with field masks, pagination, and backoff."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

from app.config import AppConfig
from app.models.lead import LeadRecord, SearchQuery

logger = logging.getLogger("maplead.places_client")

TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
PLACE_DETAILS_URL_TEMPLATE = "https://places.googleapis.com/v1/places/{place_id}"

TEXT_SEARCH_FIELD_MASK = ",".join(
    [
        "places.id",
        "places.displayName",
        "places.primaryType",
        "places.primaryTypeDisplayName",
        "places.formattedAddress",
        "places.nationalPhoneNumber",
        "places.rating",
        "places.userRatingCount",
        "places.websiteUri",
        "places.googleMapsUri",
        "nextPageToken",
    ]
)

PLACE_DETAILS_FIELD_MASK = ",".join(
    [
        "id",
        "displayName",
        "primaryType",
        "primaryTypeDisplayName",
        "formattedAddress",
        "nationalPhoneNumber",
        "rating",
        "userRatingCount",
        "websiteUri",
        "googleMapsUri",
    ]
)

_COORD_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


class PlacesAPIError(Exception):
    """Raised when Google Places API returns an error or request fails."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


@dataclass
class ApiUsageStats:
    """Tracks session API request counts for UI visibility."""

    text_search_requests: int = 0
    place_details_requests: int = 0
    retries_performed: int = 0
    last_status_code: Optional[int] = None

    @property
    def total_requests(self) -> int:
        return self.text_search_requests + self.place_details_requests


def parse_place_to_lead(
    place: Dict[str, Any],
    source: str = "Google Places API (New)",
) -> LeadRecord:
    """Parse a Google Places API (New) Place JSON object into a LeadRecord."""
    display_name_obj = place.get("displayName") or {}
    if isinstance(display_name_obj, dict):
        display_name = str(display_name_obj.get("text") or "").strip()
    else:
        display_name = str(display_name_obj).strip()

    primary_type_disp_obj = place.get("primaryTypeDisplayName") or {}
    if isinstance(primary_type_disp_obj, dict):
        primary_type_display_name = str(primary_type_disp_obj.get("text") or "").strip()
    else:
        primary_type_display_name = str(primary_type_disp_obj).strip()

    rating_raw = place.get("rating")
    rating = float(rating_raw) if rating_raw is not None else None

    count_raw = place.get("userRatingCount")
    user_rating_count = int(count_raw) if count_raw is not None else None

    return LeadRecord(
        place_id=str(place.get("id") or "").strip(),
        display_name=display_name or "Unnamed Business",
        primary_type=str(place.get("primaryType") or "").strip(),
        primary_type_display_name=primary_type_display_name,
        formatted_address=str(place.get("formattedAddress") or "").strip(),
        national_phone_number=str(place.get("nationalPhoneNumber") or "").strip(),
        rating=rating,
        user_rating_count=user_rating_count,
        website_uri=str(place.get("websiteUri") or "").strip(),
        google_maps_uri=str(place.get("googleMapsUri") or "").strip(),
        source=source,
    )


def _try_parse_coordinates(location_text: str) -> Optional[Tuple[float, float]]:
    match = _COORD_RE.match(location_text or "")
    if not match:
        return None
    lat = float(match.group(1))
    lng = float(match.group(2))
    if -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0:
        return lat, lng
    return None


class GooglePlacesClient:
    """HTTP client for Google Places API (New) Text Search and Place Details."""

    def __init__(
        self,
        config: AppConfig,
        session: Optional[requests.Session] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config
        self.session = session or requests.Session()
        self._sleep = sleep_fn
        self.usage = ApiUsageStats()

    def _headers(self, field_mask: str) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.config.google_places_api_key.strip(),
            "X-Goog-FieldMask": field_mask,
        }

    def _request_with_backoff(
        self,
        method: str,
        url: str,
        field_mask: str,
        json_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self.config.google_places_api_key.strip():
            raise PlacesAPIError(
                "Google Places API key is not configured.",
                status_code=None,
                retryable=False,
            )

        max_attempts = self.config.max_retries + 1
        last_error: Optional[PlacesAPIError] = None

        for attempt in range(max_attempts):
            try:
                logger.info(
                    "Places API %s %s (attempt %d/%d, fieldMask=%d fields)",
                    method,
                    url,
                    attempt + 1,
                    max_attempts,
                    len(field_mask.split(",")),
                )
                resp = self.session.request(
                    method=method,
                    url=url,
                    headers=self._headers(field_mask),
                    json=json_payload,
                    timeout=self.config.request_timeout_seconds,
                )
                self.usage.last_status_code = resp.status_code

                if resp.status_code == 200:
                    return resp.json()

                retryable = resp.status_code == 429 or 500 <= resp.status_code < 600
                err_msg = self._extract_error_message(resp)
                last_error = PlacesAPIError(
                    f"Google Places API error ({resp.status_code}): {err_msg}",
                    status_code=resp.status_code,
                    retryable=retryable,
                )

                if retryable and attempt < max_attempts - 1:
                    delay = self.config.retry_backoff_seconds * (2**attempt)
                    self.usage.retries_performed += 1
                    logger.warning(
                        "Retryable Places API status %d; backing off %.2fs",
                        resp.status_code,
                        delay,
                    )
                    self._sleep(delay)
                    continue
                raise last_error

            except requests.RequestException as exc:
                last_error = PlacesAPIError(
                    f"Network error contacting Google Places API: {exc}",
                    status_code=None,
                    retryable=True,
                )
                if attempt < max_attempts - 1:
                    delay = self.config.retry_backoff_seconds * (2**attempt)
                    self.usage.retries_performed += 1
                    logger.warning(
                        "Network error on Places API call; backing off %.2fs",
                        delay,
                    )
                    self._sleep(delay)
                    continue
                raise last_error from exc

        assert last_error is not None
        raise last_error

    @staticmethod
    def _extract_error_message(resp: requests.Response) -> str:
        try:
            data = resp.json()
            if isinstance(data, dict) and "error" in data:
                err = data["error"]
                if isinstance(err, dict):
                    return str(err.get("message") or err.get("status") or resp.text)
        except ValueError:
            pass
        return (resp.text or resp.reason or "Unknown error")[:300]

    def search_text(
        self,
        query: SearchQuery,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[LeadRecord]:
        """Execute paginated Text Search (New) up to query.max_results."""
        results: List[LeadRecord] = []
        seen_ids: set[str] = set()
        page_token: Optional[str] = None
        target_max = max(1, min(query.max_results, 60))

        coords = _try_parse_coordinates(query.location)

        while len(results) < target_max:
            remaining = target_max - len(results)
            page_size = min(20, remaining)

            payload: Dict[str, Any] = {
                "textQuery": query.build_text_query(),
                "pageSize": page_size,
            }
            if query.included_type:
                payload["includedType"] = query.included_type
            if coords and query.radius_meters:
                payload["locationBias"] = {
                    "circle": {
                        "center": {"latitude": coords[0], "longitude": coords[1]},
                        "radius": float(min(max(query.radius_meters, 100), 50000)),
                    }
                }
            if page_token:
                payload["pageToken"] = page_token

            self.usage.text_search_requests += 1
            data = self._request_with_backoff(
                method="POST",
                url=TEXT_SEARCH_URL,
                field_mask=TEXT_SEARCH_FIELD_MASK,
                json_payload=payload,
            )

            places = data.get("places") or []
            for place in places:
                lead = parse_place_to_lead(place, source="Google Places API (New)")
                if lead.place_id and lead.place_id not in seen_ids:
                    seen_ids.add(lead.place_id)
                    results.append(lead)
                    if len(results) >= target_max:
                        break

            if progress_callback:
                progress_callback(len(results), target_max)

            page_token = data.get("nextPageToken")
            if not page_token or not places or len(results) >= target_max:
                break

        return results

    def get_place_details(self, place_id: str) -> LeadRecord:
        """Fetch fresh Place Details (New) for a single Place ID."""
        clean_id = place_id.strip()
        if not clean_id:
            raise PlacesAPIError("place_id cannot be empty.", retryable=False)

        self.usage.place_details_requests += 1
        url = PLACE_DETAILS_URL_TEMPLATE.format(place_id=clean_id)
        data = self._request_with_backoff(
            method="GET",
            url=url,
            field_mask=PLACE_DETAILS_FIELD_MASK,
        )
        return parse_place_to_lead(data, source="Google Places API (New)")
