"""Data models for MAPLEAD."""

from app.models.lead import (
    BUSINESS_CATEGORIES,
    CONTACT_STATUSES,
    WEBSITE_STATUS_MISSING,
    WEBSITE_STATUS_PRESENT,
    LeadRecord,
    ScoreFactor,
    SearchQuery,
)
from app.models.scoring_config import ScoringConfig

__all__ = [
    "BUSINESS_CATEGORIES",
    "CONTACT_STATUSES",
    "WEBSITE_STATUS_MISSING",
    "WEBSITE_STATUS_PRESENT",
    "LeadRecord",
    "ScoreFactor",
    "SearchQuery",
    "ScoringConfig",
]
