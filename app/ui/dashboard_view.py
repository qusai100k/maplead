"""Dashboard view showing KPIs, CRM pipeline counts, and recent searches."""

from __future__ import annotations

from typing import Dict, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database.db_manager import SearchHistoryEntry
from app.models.lead import LeadRecord


class _KpiCard(QFrame):
    def __init__(self, title: str, initial_value: str = "0") -> None:
        super().__init__()
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        self.value_label = QLabel(initial_value)
        self.value_label.setObjectName("KpiValue")
        self.title_label = QLabel(title)
        self.title_label.setObjectName("KpiLabel")

        layout.addWidget(self.value_label)
        layout.addWidget(self.title_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class DashboardView(QWidget):
    """Overview metrics and recent searches dashboard."""

    rerun_search_requested = Signal(str, str, str)  # location, category, keyword
    open_search_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(18)

        # Header
        header_row = QHBoxLayout()
        title = QLabel("Dashboard")
        title.setObjectName("SectionTitle")
        header_row.addWidget(title)
        header_row.addStretch()

        new_search_btn = QPushButton("New Lead Search")
        new_search_btn.setObjectName("PrimaryButton")
        new_search_btn.clicked.connect(self.open_search_requested.emit)
        header_row.addWidget(new_search_btn)
        layout.addLayout(header_row)

        # Session KPI cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.card_total = _KpiCard("Total Discovered Businesses")
        self.card_no_web = _KpiCard("No Website Listed on Google")
        self.card_has_web = _KpiCard("Leads With Websites")
        self.card_avg_score = _KpiCard("Average Lead Score", "0.0")
        for card in (
            self.card_total,
            self.card_no_web,
            self.card_has_web,
            self.card_avg_score,
        ):
            kpi_row.addWidget(card)
        layout.addLayout(kpi_row)

        # Saved CRM summary strip
        crm_frame = QFrame()
        crm_frame.setObjectName("Card")
        crm_layout = QHBoxLayout(crm_frame)
        crm_layout.setContentsMargins(16, 12, 16, 12)
        self.crm_summary_label = QLabel(
            "Saved CRM Pipeline: 0 Total | 0 New | 0 Contacted | 0 Interested | 0 Not Interested"
        )
        crm_layout.addWidget(self.crm_summary_label)
        layout.addWidget(crm_frame)

        # Recent searches table
        recent_label = QLabel("Recent Searches")
        recent_label.setObjectName("SectionTitle")
        layout.addWidget(recent_label)

        self.history_table = QTableWidget(0, 8)
        self.history_table.setHorizontalHeaderLabels(
            [
                "Location",
                "Category",
                "Keyword",
                "Results",
                "No Website",
                "Avg Score",
                "Mode",
                "Timestamp (UTC)",
            ]
        )
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.history_table.doubleClicked.connect(self._on_row_double_clicked)
        layout.addWidget(self.history_table, 1)

        hint = QLabel("Tip: Double-click any recent search row to re-run it in Search Workspace.")
        hint.setObjectName("MutedLabel")
        layout.addWidget(hint)

    def update_metrics(
        self,
        session_leads: List[LeadRecord],
        crm_stats: Dict[str, int],
        recent_searches: List[SearchHistoryEntry],
    ) -> None:
        total = len(session_leads)
        no_web = sum(1 for l in session_leads if not l.has_website_listed)
        has_web = total - no_web
        avg_score = (
            round(sum(l.lead_score for l in session_leads) / total, 1) if total else 0.0
        )

        self.card_total.set_value(str(total))
        self.card_no_web.set_value(str(no_web))
        self.card_has_web.set_value(str(has_web))
        self.card_avg_score.set_value(f"{avg_score:.1f}")

        self.crm_summary_label.setText(
            f"Saved CRM Pipeline: {crm_stats.get('Total', 0)} Total  |  "
            f"{crm_stats.get('New', 0)} New  |  "
            f"{crm_stats.get('Contacted', 0)} Contacted  |  "
            f"{crm_stats.get('Interested', 0)} Interested  |  "
            f"{crm_stats.get('Not Interested', 0)} Not Interested"
        )

        self.history_table.setRowCount(len(recent_searches))
        for row_idx, entry in enumerate(recent_searches):
            values = [
                entry.location,
                entry.category,
                entry.keyword or "—",
                str(entry.result_count),
                str(entry.no_website_count),
                f"{entry.avg_score:.1f}",
                "Mock" if entry.is_mock else "Live API",
                entry.created_at,
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                    if col_idx in (3, 4, 5, 6)
                    else Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                )
                self.history_table.setItem(row_idx, col_idx, item)

    def _on_row_double_clicked(self) -> None:
        row = self.history_table.currentRow()
        if row < 0:
            return
        location = self.history_table.item(row, 0).text()
        category = self.history_table.item(row, 1).text()
        kw_text = self.history_table.item(row, 2).text()
        keyword = "" if kw_text == "—" else kw_text
        self.rerun_search_requested.emit(location, category, keyword)
