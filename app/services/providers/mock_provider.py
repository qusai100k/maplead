"""Offline mock business provider adapter."""

from __future__ import annotations

from typing import Callable, List, Optional

from app.models.lead import LeadRecord, SearchQuery
from app.services.mock_places_service import MockPlacesService
from app.services.providers.base import BusinessDataProvider


class MockBusinessProvider(BusinessDataProvider):
    """Offline mock provider used only when Mock Mode is enabled."""

    provider_id = "mock"
    display_name = "Mock Data (Offline)"
    requires_api_key = False

    def __init__(self) -> None:
        self.service = MockPlacesService()

    def search_text(
        self,
        query: SearchQuery,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[LeadRecord]:
        return self.service.search_text(query, progress_callback=progress_callback)

    def get_place_details(self, place_id: str) -> Optional[LeadRecord]:
        return self.service.get_place_details(place_id)

    def get_usage_summary(self) -> str:
        return f"Mock Mode Active (0 live API calls | {self.service.search_calls} mock searches)"
