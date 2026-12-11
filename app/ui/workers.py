"""Background QThread workers for non-blocking provider searches."""

from __future__ import annotations

from typing import List

from PySide6.QtCore import QThread, Signal

from app.models.lead import LeadRecord, SearchQuery
from app.services.google_places_client import PlacesAPIError
from app.services.providers.base import BusinessDataProvider, ProviderError
from app.services.scoring_engine import LeadScoringEngine


class SearchWorker(QThread):
    """Runs business discovery and scoring off the main UI thread."""

    progress = Signal(int, int)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        provider: BusinessDataProvider,
        scoring_engine: LeadScoringEngine,
        query: SearchQuery,
    ) -> None:
        super().__init__()
        self._provider = provider
        self._scoring_engine = scoring_engine
        self._query = query

    def run(self) -> None:
        try:
            leads: List[LeadRecord] = self._provider.search_text(
                self._query,
                progress_callback=lambda cur, tot: self.progress.emit(cur, tot),
            )
            self._scoring_engine.score_batch(leads)
            self.completed.emit(leads)
        except (ProviderError, PlacesAPIError) as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # pragma: no cover - defensive UI guard
            self.failed.emit(f"Unexpected search error: {exc}")


class RefreshDetailsWorker(QThread):
    """Refreshes a single business ID's details off the UI thread."""

    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        provider: BusinessDataProvider,
        scoring_engine: LeadScoringEngine,
        place_id: str,
    ) -> None:
        super().__init__()
        self._provider = provider
        self._scoring_engine = scoring_engine
        self._place_id = place_id

    def run(self) -> None:
        try:
            lead = self._provider.get_place_details(self._place_id)
            if lead is None:
                self.failed.emit(f"No details found for ID: {self._place_id}")
                return
            self._scoring_engine.score_lead(lead)
            self.completed.emit(lead)
        except (ProviderError, PlacesAPIError) as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # pragma: no cover
            self.failed.emit(f"Unexpected refresh error: {exc}")
