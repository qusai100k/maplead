"""SQLite CRM & search history manager respecting Google Places storage rules.

Only Place IDs, user-created CRM metadata (notes, contact status, tags),
computed lead scores, and search history are persisted permanently in SQLite.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from app.models.lead import CONTACT_STATUSES, LeadRecord, ScoreFactor


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class SavedLeadCRM:
    """Persisted CRM record keyed by Google Place ID."""

    place_id: str
    contact_status: str
    notes: str
    tags: List[str]
    lead_score: int
    score_breakdown: List[ScoreFactor]
    website_status: str
    created_at: str
    updated_at: str


@dataclass
class SearchHistoryEntry:
    """Persisted summary of a past search run."""

    id: int
    location: str
    category: str
    keyword: str
    radius_meters: Optional[int]
    result_count: int
    no_website_count: int
    avg_score: float
    is_mock: bool
    created_at: str


class DatabaseManager:
    """Manages SQLite persistence for CRM leads and search history."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS leads_crm (
                    place_id TEXT PRIMARY KEY,
                    contact_status TEXT NOT NULL DEFAULT 'New',
                    notes TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    lead_score INTEGER NOT NULL DEFAULT 0,
                    score_breakdown_json TEXT NOT NULL DEFAULT '[]',
                    website_status TEXT NOT NULL DEFAULT 'No website listed on Google',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS search_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location TEXT NOT NULL,
                    category TEXT NOT NULL,
                    keyword TEXT NOT NULL DEFAULT '',
                    radius_meters INTEGER,
                    result_count INTEGER NOT NULL DEFAULT 0,
                    no_website_count INTEGER NOT NULL DEFAULT 0,
                    avg_score REAL NOT NULL DEFAULT 0.0,
                    is_mock INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_leads_status ON leads_crm(contact_status)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_history_created ON search_history(created_at DESC)"
            )

    def close(self) -> None:
        self._conn.close()

    def save_lead(self, lead: LeadRecord) -> SavedLeadCRM:
        """Insert or update a CRM lead record by unique place_id (prevents duplicates)."""
        if not lead.place_id.strip():
            raise ValueError("Cannot save lead without a valid place_id.")

        status = lead.contact_status if lead.contact_status in CONTACT_STATUSES else "New"
        now = _utc_now_iso()
        tags_json = json.dumps(sorted({t.strip() for t in lead.tags if t.strip()}))
        breakdown_json = json.dumps(
            [
                {
                    "name": f.name,
                    "points": f.points,
                    "max_points": f.max_points,
                    "reason": f.reason,
                }
                for f in lead.score_breakdown
            ]
        )

        existing = self.get_saved_lead(lead.place_id)
        created_at = existing.created_at if existing else now

        with self._conn:
            self._conn.execute(
                """
                INSERT INTO leads_crm (
                    place_id, contact_status, notes, tags_json,
                    lead_score, score_breakdown_json, website_status,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(place_id) DO UPDATE SET
                    contact_status = excluded.contact_status,
                    notes = excluded.notes,
                    tags_json = excluded.tags_json,
                    lead_score = excluded.lead_score,
                    score_breakdown_json = excluded.score_breakdown_json,
                    website_status = excluded.website_status,
                    updated_at = excluded.updated_at
                """,
                (
                    lead.place_id.strip(),
                    status,
                    lead.notes,
                    tags_json,
                    int(lead.lead_score),
                    breakdown_json,
                    lead.website_status,
                    created_at,
                    now,
                ),
            )

        lead.is_saved = True
        lead.created_at = created_at
        lead.updated_at = now
        saved = self.get_saved_lead(lead.place_id)
        assert saved is not None
        return saved

    def get_saved_lead(self, place_id: str) -> Optional[SavedLeadCRM]:
        row = self._conn.execute(
            "SELECT * FROM leads_crm WHERE place_id = ?",
            (place_id.strip(),),
        ).fetchone()
        if not row:
            return None
        return self._row_to_saved_lead(row)

    def list_saved_leads(self, contact_status: Optional[str] = None) -> List[SavedLeadCRM]:
        if contact_status and contact_status != "All":
            rows = self._conn.execute(
                "SELECT * FROM leads_crm WHERE contact_status = ? ORDER BY updated_at DESC",
                (contact_status,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM leads_crm ORDER BY updated_at DESC"
            ).fetchall()
        return [self._row_to_saved_lead(r) for r in rows]

    def delete_saved_lead(self, place_id: str) -> bool:
        with self._conn:
            cur = self._conn.execute(
                "DELETE FROM leads_crm WHERE place_id = ?",
                (place_id.strip(),),
            )
            return cur.rowcount > 0

    def update_lead_status(self, place_id: str, contact_status: str) -> bool:
        if contact_status not in CONTACT_STATUSES:
            raise ValueError(f"Invalid contact_status: {contact_status}")
        now = _utc_now_iso()
        with self._conn:
            cur = self._conn.execute(
                "UPDATE leads_crm SET contact_status = ?, updated_at = ? WHERE place_id = ?",
                (contact_status, now, place_id.strip()),
            )
            return cur.rowcount > 0

    def update_lead_notes_and_tags(
        self, place_id: str, notes: str, tags: List[str]
    ) -> bool:
        now = _utc_now_iso()
        tags_json = json.dumps(sorted({t.strip() for t in tags if t.strip()}))
        with self._conn:
            cur = self._conn.execute(
                "UPDATE leads_crm SET notes = ?, tags_json = ?, updated_at = ? WHERE place_id = ?",
                (notes, tags_json, now, place_id.strip()),
            )
            return cur.rowcount > 0

    def merge_crm_state(self, leads: List[LeadRecord]) -> List[LeadRecord]:
        """Overlay persisted CRM state onto in-memory LeadRecord objects."""
        if not leads:
            return leads
        place_ids = [lead.place_id for lead in leads if lead.place_id]
        if not place_ids:
            return leads

        placeholders = ",".join("?" for _ in place_ids)
        rows = self._conn.execute(
            f"SELECT * FROM leads_crm WHERE place_id IN ({placeholders})",
            place_ids,
        ).fetchall()
        crm_map: Dict[str, SavedLeadCRM] = {
            row["place_id"]: self._row_to_saved_lead(row) for row in rows
        }

        for lead in leads:
            saved = crm_map.get(lead.place_id)
            if saved:
                lead.is_saved = True
                lead.contact_status = saved.contact_status
                lead.notes = saved.notes
                lead.tags = saved.tags
                lead.created_at = saved.created_at
                lead.updated_at = saved.updated_at
        return leads

    def record_search_history(
        self,
        location: str,
        category: str,
        keyword: str,
        radius_meters: Optional[int],
        leads: List[LeadRecord],
        is_mock: bool,
    ) -> int:
        no_web = sum(1 for l in leads if not l.has_website_listed)
        avg_score = (
            round(sum(l.lead_score for l in leads) / len(leads), 1) if leads else 0.0
        )
        now = _utc_now_iso()
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO search_history (
                    location, category, keyword, radius_meters,
                    result_count, no_website_count, avg_score, is_mock, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    location.strip(),
                    category,
                    keyword.strip(),
                    radius_meters,
                    len(leads),
                    no_web,
                    avg_score,
                    1 if is_mock else 0,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_recent_searches(self, limit: int = 10) -> List[SearchHistoryEntry]:
        rows = self._conn.execute(
            "SELECT * FROM search_history ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            SearchHistoryEntry(
                id=int(r["id"]),
                location=r["location"],
                category=r["category"],
                keyword=r["keyword"],
                radius_meters=r["radius_meters"],
                result_count=int(r["result_count"]),
                no_website_count=int(r["no_website_count"]),
                avg_score=float(r["avg_score"]),
                is_mock=bool(r["is_mock"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def get_saved_summary_stats(self) -> Dict[str, int]:
        rows = self._conn.execute(
            "SELECT contact_status, COUNT(*) AS cnt FROM leads_crm GROUP BY contact_status"
        ).fetchall()
        counts = {status: 0 for status in CONTACT_STATUSES}
        total = 0
        for r in rows:
            counts[r["contact_status"]] = int(r["cnt"])
            total += int(r["cnt"])
        counts["Total"] = total
        return counts

    @staticmethod
    def _row_to_saved_lead(row: sqlite3.Row) -> SavedLeadCRM:
        try:
            tags = json.loads(row["tags_json"] or "[]")
        except json.JSONDecodeError:
            tags = []
        try:
            raw_factors = json.loads(row["score_breakdown_json"] or "[]")
            breakdown = [
                ScoreFactor(
                    name=str(f.get("name", "")),
                    points=int(f.get("points", 0)),
                    max_points=int(f.get("max_points", 0)),
                    reason=str(f.get("reason", "")),
                )
                for f in raw_factors
            ]
        except (json.JSONDecodeError, TypeError, ValueError):
            breakdown = []

        return SavedLeadCRM(
            place_id=row["place_id"],
            contact_status=row["contact_status"],
            notes=row["notes"],
            tags=tags,
            lead_score=int(row["lead_score"]),
            score_breakdown=breakdown,
            website_status=row["website_status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
