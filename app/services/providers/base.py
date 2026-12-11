"""Abstract provider interface and shared error/usage types for business discovery."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, List, Optional

from app.models.lead import LeadRecord, SearchQuery


class ProviderError(Exception):
    """Raised when a business data provider fails to execute a request."""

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
class ProviderUsage:
    """Tracks session usage metrics for any business data provider."""

    search_requests: int = 0
    detail_requests: int = 0
    cache_hits: int = 0
    retries_performed: int = 0
    last_status_code: Optional[int] = None


class BusinessDataProvider(ABC):
    """Pluggable interface for business discovery providers."""

    provider_id: str = "base"
    display_name: str = "Base Provider"
    requires_api_key: bool = False

    @abstractmethod
    def search_text(
        self,
        query: SearchQuery,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[LeadRecord]:
        """Discover businesses matching the search query."""

    @abstractmethod
    def get_place_details(self, place_id: str) -> Optional[LeadRecord]:
        """Fetch fresh details for a single business identifier."""

    @abstractmethod
    def get_usage_summary(self) -> str:
        """Return a human-readable usage summary for the UI header."""
