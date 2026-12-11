"""Optional Google Places API (New) provider adapter."""

from __future__ import annotations

from typing import Callable, List, Optional

from app.config import AppConfig
from app.models.lead import LeadRecord, SearchQuery
from app.services.google_places_client import GooglePlacesClient, PlacesAPIError
from app.services.providers.base import BusinessDataProvider, ProviderError


class GooglePlacesProvider(BusinessDataProvider):
    """Wraps GooglePlacesClient behind the pluggable BusinessDataProvider interface."""

    provider_id = "google_places"
    display_name = "Google Places API (New)"
    requires_api_key = True

    def __init__(self, config: AppConfig) -> None:
        self.client = GooglePlacesClient(config)

    def search_text(
        self,
        query: SearchQuery,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[LeadRecord]:
        try:
            return self.client.search_text(query, progress_callback=progress_callback)
        except PlacesAPIError as exc:
            raise ProviderError(
                str(exc), status_code=exc.status_code, retryable=exc.retryable
            ) from exc

    def get_place_details(self, place_id: str) -> Optional[LeadRecord]:
        try:
            return self.client.get_place_details(place_id)
        except PlacesAPIError as exc:
            raise ProviderError(
                str(exc), status_code=exc.status_code, retryable=exc.retryable
            ) from exc

    def get_usage_summary(self) -> str:
        u = self.client.usage
        return (
            f"Google Places API: {u.text_search_requests} searches | "
            f"{u.place_details_requests} details | {u.retries_performed} retries"
        )
