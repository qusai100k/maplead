"""Configurable weights and thresholds for the MAPLEAD scoring engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class ScoringConfig:
    """Transparent, configurable scoring weights (default total = 100)."""

    no_website_weight: int = 35
    rating_weight: int = 20
    review_count_weight: int = 15
    phone_available_weight: int = 10
    independent_indicator_weight: int = 10
    data_completeness_weight: int = 10

    # Thresholds
    min_good_rating: float = 3.8
    ideal_rating: float = 4.5
    min_reviews_for_points: int = 5
    sweet_spot_min_reviews: int = 15
    sweet_spot_max_reviews: int = 250

    @property
    def max_total_score(self) -> int:
        return (
            self.no_website_weight
            + self.rating_weight
            + self.review_count_weight
            + self.phone_available_weight
            + self.independent_indicator_weight
            + self.data_completeness_weight
        )

    def validate(self) -> List[str]:
        errors: List[str] = []
        weights = [
            ("no_website_weight", self.no_website_weight),
            ("rating_weight", self.rating_weight),
            ("review_count_weight", self.review_count_weight),
            ("phone_available_weight", self.phone_available_weight),
            ("independent_indicator_weight", self.independent_indicator_weight),
            ("data_completeness_weight", self.data_completeness_weight),
        ]
        for name, val in weights:
            if val < 0:
                errors.append(f"{name} must be non-negative.")
        if self.max_total_score <= 0:
            errors.append("Total scoring weight must be greater than 0.")
        if not (0.0 <= self.min_good_rating <= self.ideal_rating <= 5.0):
            errors.append("Rating thresholds must satisfy 0 <= min_good_rating <= ideal_rating <= 5.")
        return errors
