"""Tests for UTF-8 CSV export."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from app.models.lead import WEBSITE_STATUS_MISSING_OSM, LeadRecord
from app.services.csv_exporter import CSV_HEADERS, export_leads_to_csv


class TestCsvExporter(unittest.TestCase):
    def test_export_utf8_preserves_unicode_and_headers(self) -> None:
        leads = [
            LeadRecord(
                place_id="osm:node/42",
                display_name="Café Crème & Crêpes",
                primary_type_display_name="Cafe",
                formatted_address="Jl. Pemuda No. 5, Surabaya",
                latitude=-7.265,
                longitude=112.749,
                national_phone_number="+62 31 5550199",
                website_uri="",
                lead_score=95,
                google_maps_uri="https://www.openstreetmap.org/node/42",
                contact_status="Interested",
                is_saved=True,
                tags=["coffee", "priority"],
                notes="Owner requested mockups — follow up Monday",
                source="OpenStreetMap (Overpass API)",
            )
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "leads.csv"
            count = export_leads_to_csv(leads, out)
            self.assertEqual(count, 1)

            with out.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))

            self.assertEqual(rows[0], CSV_HEADERS)
            self.assertEqual(rows[1][1], "Café Crème & Crêpes")
            self.assertEqual(rows[1][4], "-7.26500, 112.74900")
            self.assertEqual(rows[1][8], WEBSITE_STATUS_MISSING_OSM)
            self.assertEqual(rows[1][10], "95")
            self.assertEqual(rows[1][11], "https://www.openstreetmap.org/node/42")
            self.assertEqual(rows[1][12], "Interested")


if __name__ == "__main__":
    unittest.main()
