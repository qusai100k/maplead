"""Transparent 0-100 lead scoring engine with configurable weights."""

from __future__ import annotations

from typing import List, Tuple

from app.models.lead import LeadRecord, ScoreFactor
from app.models.scoring_config import ScoringConfig

# Heuristic local-business primary types (not an assertion of legal ownership)
_LOCAL_SERVICE_TYPES = {
    "restaurant",
    "fast_food",
    "cafe",
    "coffee",
    "barber_shop",
    "barber",
    "hairdresser",
    "beauty_salon",
    "beauty",
    "dental_clinic",
    "dentist",
    "medical_clinic",
    "clinic",
    "doctors",
    "car_repair",
    "bakery",
    "florist",
    "laundry",
    "pet_store",
    "school",
    "language_school",
    "fitness_centre",
    "gym",
}

# Common multi-location chain keywords (used only as an observable name heuristic)
_CHAIN_NAME_HINTS = (
    "starbucks",
    "mcdonald",
    "kfc",
    "burger king",
    "subway",
    "domino",
    "pizza hut",
    "hilton",
    "marriott",
    "hyatt",
    "ace hardware",
    "walmart",
    "target",
    "7-eleven",
)


class LeadScoringEngine:
    """Computes an explainable 0-100 score for a discovered business lead."""

    def __init__(self, config: ScoringConfig | None = None) -> None:
        self.config = config or ScoringConfig()

    def score_lead(self, lead: LeadRecord) -> Tuple[int, List[ScoreFactor]]:
        """Score a LeadRecord and attach breakdown; returns (total_score, factors)."""
        cfg = self.config
        factors: List[ScoreFactor] = []

        # 1. No website listed
        if not lead.has_website_listed:
            pts = cfg.no_website_weight
            reason = f"{lead.website_status} (strong web-design prospect)."
        else:
            pts = 0
            reason = "Website URL is already listed in the record."
        factors.append(
            ScoreFactor(
                name="No Website Listed",
                points=pts,
                max_points=cfg.no_website_weight,
                reason=reason,
            )
        )

        # 2. Good Google rating (when available from provider)
        if lead.rating is None:
            r_pts = 0
            r_reason = "No rating data provided by this data source."
        elif lead.rating >= cfg.ideal_rating:
            r_pts = cfg.rating_weight
            r_reason = f"Strong rating ({lead.rating:.1f} >= {cfg.ideal_rating:.1f})."
        elif lead.rating >= cfg.min_good_rating:
            ratio = (lead.rating - cfg.min_good_rating) / max(
                0.1, cfg.ideal_rating - cfg.min_good_rating
            )
            r_pts = int(round(cfg.rating_weight * (0.5 + 0.5 * ratio)))
            r_reason = f"Good rating ({lead.rating:.1f} >= {cfg.min_good_rating:.1f})."
        else:
            r_pts = int(round(cfg.rating_weight * 0.25))
            r_reason = f"Below target rating ({lead.rating:.1f} < {cfg.min_good_rating:.1f})."
        factors.append(
            ScoreFactor(
                name="Rating",
                points=r_pts,
                max_points=cfg.rating_weight,
                reason=r_reason,
            )
        )

        # 3. Suitable review count
        reviews = lead.user_rating_count
        if reviews is None or reviews < cfg.min_reviews_for_points:
            rev_pts = 0
            rev_reason = (
                f"No or low review count ({reviews if reviews is not None else 'N/A'})."
            )
        elif cfg.sweet_spot_min_reviews <= reviews <= cfg.sweet_spot_max_reviews:
            rev_pts = cfg.review_count_weight
            rev_reason = (
                f"Ideal active review volume ({reviews} reviews in "
                f"{cfg.sweet_spot_min_reviews}-{cfg.sweet_spot_max_reviews} range)."
            )
        elif reviews > cfg.sweet_spot_max_reviews:
            rev_pts = int(round(cfg.review_count_weight * 0.7))
            rev_reason = f"High review volume ({reviews} reviews; established presence)."
        else:
            rev_pts = int(round(cfg.review_count_weight * 0.5))
            rev_reason = f"Emerging review volume ({reviews} reviews)."
        factors.append(
            ScoreFactor(
                name="Review Count",
                points=rev_pts,
                max_points=cfg.review_count_weight,
                reason=rev_reason,
            )
        )

        # 4. Available phone number
        if lead.national_phone_number.strip():
            p_pts = cfg.phone_available_weight
            p_reason = "Phone number listed for direct outreach."
        else:
            p_pts = 0
            p_reason = "No phone number listed in record."
        factors.append(
            ScoreFactor(
                name="Phone Availability",
                points=p_pts,
                max_points=cfg.phone_available_weight,
                reason=p_reason,
            )
        )

        # 5. Independent local business indicators
        name_lower = lead.display_name.lower()
        looks_like_chain = any(hint in name_lower for hint in _CHAIN_NAME_HINTS)
        if looks_like_chain:
            ind_pts = 0
            ind_reason = "Name matches a known multi-location chain indicator."
        elif lead.primary_type in _LOCAL_SERVICE_TYPES:
            ind_pts = cfg.independent_indicator_weight
            ind_reason = (
                f"Local service category ({lead.category_label}) without chain indicators."
            )
        else:
            ind_pts = int(round(cfg.independent_indicator_weight * 0.6))
            ind_reason = "No chain indicators detected in listing name."
        factors.append(
            ScoreFactor(
                name="Local Business Indicators",
                points=ind_pts,
                max_points=cfg.independent_indicator_weight,
                reason=ind_reason,
            )
        )

        # 6. Data completeness
        present_fields = sum(
            [
                bool(lead.display_name.strip()),
                bool(lead.formatted_address.strip()),
                bool(lead.national_phone_number.strip()),
                bool(lead.primary_type.strip() or lead.primary_type_display_name.strip()),
                bool(lead.coordinates_text) or (lead.rating is not None),
                bool(lead.map_url),
            ]
        )
        comp_pts = int(round((present_fields / 6.0) * cfg.data_completeness_weight))
        factors.append(
            ScoreFactor(
                name="Data Completeness",
                points=comp_pts,
                max_points=cfg.data_completeness_weight,
                reason=f"{present_fields}/6 core listing fields populated.",
            )
        )

        raw_total = sum(f.points for f in factors)
        max_possible = cfg.max_total_score
        normalized = int(round((raw_total / max_possible) * 100)) if max_possible > 0 else 0
        normalized = max(0, min(100, normalized))

        lead.lead_score = normalized
        lead.score_breakdown = factors
        return normalized, factors

    def score_batch(self, leads: List[LeadRecord]) -> List[LeadRecord]:
        for lead in leads:
            self.score_lead(lead)
        return leads
