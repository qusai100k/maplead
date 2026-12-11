"""Tests for SQLite CRM operations, duplicate prevention, and search history."""

from __future__ import annotations

import unittest
from pathlib import Path

from app.database.db_manager import DatabaseManager
from app.models.lead import LeadRecord, ScoreFactor


class TestDatabaseManager(unittest.TestCase):
    def setUp(self) -> None:
        self.db = DatabaseManager(Path(":memory:"))

    def tearDown(self) -> None:
        self.db.close()

    def test_save_and_prevent_duplicate_place_id(self) -> None:
        lead = LeadRecord(
            place_id="place_dup_1",
            display_name="Studio Barber",
            lead_score=85,
            score_breakdown=[
                ScoreFactor("No Website Listed", 35, 35, "Missing website")
            ],
            contact_status="New",
            notes="Initial note",
            tags=["barber", "priority"],
        )
        first = self.db.save_lead(lead)
        self.assertEqual(first.place_id, "place_dup_1")

        # Save same place_id again with updated status/notes -> should update, not duplicate
        lead.contact_status = "Contacted"
        lead.notes = "Called owner"
        second = self.db.save_lead(lead)

        all_saved = self.db.list_saved_leads()
        self.assertEqual(len(all_saved), 1)
        self.assertEqual(second.contact_status, "Contacted")
        self.assertEqual(second.notes, "Called owner")
        self.assertEqual(second.created_at, first.created_at)

    def test_merge_crm_state_and_summary_stats(self) -> None:
        lead1 = LeadRecord(
            place_id="p1",
            display_name="Cafe A",
            contact_status="Interested",
            notes="Wants proposal",
            tags=["hot"],
        )
        lead2 = LeadRecord(
            place_id="p2",
            display_name="Gym B",
            contact_status="Not Interested",
        )
        self.db.save_lead(lead1)
        self.db.save_lead(lead2)

        stats = self.db.get_saved_summary_stats()
        self.assertEqual(stats["Total"], 2)
        self.assertEqual(stats["Interested"], 1)
        self.assertEqual(stats["Not Interested"], 1)

        fresh = [
            LeadRecord(place_id="p1", display_name="Cafe A"),
            LeadRecord(place_id="p3", display_name="Clinic C"),
        ]
        self.db.merge_crm_state(fresh)
        self.assertTrue(fresh[0].is_saved)
        self.assertEqual(fresh[0].contact_status, "Interested")
        self.assertEqual(fresh[0].notes, "Wants proposal")
        self.assertFalse(fresh[1].is_saved)

    def test_record_and_list_search_history(self) -> None:
        leads = [
            LeadRecord(place_id="a", display_name="A", website_uri="", lead_score=80),
            LeadRecord(
                place_id="b",
                display_name="B",
                website_uri="https://b.com",
                lead_score=40,
            ),
        ]
        self.db.record_search_history(
            location="Surabaya",
            category="Cafés & Coffee Shops",
            keyword="",
            radius_meters=5000,
            leads=leads,
            is_mock=True,
        )
        history = self.db.get_recent_searches(limit=5)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].location, "Surabaya")
        self.assertEqual(history[0].result_count, 2)
        self.assertEqual(history[0].no_website_count, 1)
        self.assertAlmostEqual(history[0].avg_score, 60.0)


if __name__ == "__main__":
    unittest.main()
