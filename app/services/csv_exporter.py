"""UTF-8 CSV export service for selected or filtered leads."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable, List

from app.models.lead import LeadRecord

CSV_HEADERS: List[str] = [
    "Place / OSM ID",
    "Business Name",
    "Category",
    "Address",
    "Coordinates",
    "Phone",
    "Rating",
    "Review Count",
    "Website Status",
    "Website URL",
    "Lead Score",
    "Map URL",
    "Contact Status",
    "Saved",
    "Tags",
    "Notes",
    "Source",
]


def export_leads_to_csv(
    leads: Iterable[LeadRecord],
    output_path: Path,
    include_bom: bool = True,
) -> int:
    """Export leads to a UTF-8 CSV file. Returns number of exported rows."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    encoding = "utf-8-sig" if include_bom else "utf-8"

    count = 0
    with output_path.open("w", newline="", encoding=encoding) as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADERS)
        for lead in leads:
            writer.writerow(
                [
                    lead.place_id,
                    lead.display_name,
                    lead.category_label,
                    lead.formatted_address,
                    lead.coordinates_text,
                    lead.national_phone_number,
                    f"{lead.rating:.1f}" if lead.rating is not None else "",
                    str(lead.user_rating_count) if lead.user_rating_count is not None else "",
                    lead.website_status,
                    lead.website_uri,
                    str(lead.lead_score),
                    lead.map_url,
                    lead.contact_status,
                    "Yes" if lead.is_saved else "No",
                    ", ".join(lead.tags),
                    lead.notes,
                    lead.source,
                ]
            )
            count += 1
    return count
