"""Search Workspace view combining search controls, provider status, results table, and details."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.models.lead import BUSINESS_CATEGORIES, SearchQuery
from app.ui.lead_details_panel import LeadDetailsPanel
from app.ui.results_table_widget import ResultsTableWidget


class SearchWorkspaceView(QWidget):
    """Main lead discovery workspace."""

    search_requested = Signal(object)  # SearchQuery
    switch_to_osm_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        # Top header + visible provider badge + usage visibility
        header_row = QHBoxLayout()
        title = QLabel("Search Workspace")
        title.setObjectName("SectionTitle")
        header_row.addWidget(title)

        self.workspace_mode_badge = QLabel("OPENSTREETMAP (OVERPASS API)")
        self.workspace_mode_badge.setObjectName("LiveBadge")
        header_row.addWidget(self.workspace_mode_badge)

        self.switch_live_btn = QPushButton("Switch to Live OpenStreetMap")
        self.switch_live_btn.setObjectName("SecondaryAccentButton")
        self.switch_live_btn.setVisible(False)
        self.switch_live_btn.clicked.connect(self.switch_to_osm_requested.emit)
        header_row.addWidget(self.switch_live_btn)

        header_row.addStretch()

        self.api_usage_label = QLabel("OSM Overpass: 0 searches | 0 details | 0 cache hits")
        self.api_usage_label.setObjectName("MutedLabel")
        header_row.addWidget(self.api_usage_label)
        layout.addLayout(header_row)

        # Search form card
        form_card = QFrame()
        form_card.setObjectName("Card")
        grid = QGridLayout(form_card)
        grid.setContentsMargins(14, 12, 14, 12)
        grid.setSpacing(10)

        grid.addWidget(QLabel("City / Area (or lat,lon):"), 0, 0)
        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("e.g., Surabaya, Indonesia or Austin, TX or -7.2575, 112.7521")
        self.location_input.returnPressed.connect(self._emit_search)
        grid.addWidget(self.location_input, 0, 1)

        grid.addWidget(QLabel("Business Category:"), 0, 2)
        self.category_combo = QComboBox()
        self.category_combo.addItems(list(BUSINESS_CATEGORIES.keys()))
        grid.addWidget(self.category_combo, 0, 3)

        grid.addWidget(QLabel("Custom Keyword:"), 1, 0)
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("Optional: coffee, dentist, barber, bakery...")
        self.keyword_input.returnPressed.connect(self._emit_search)
        grid.addWidget(self.keyword_input, 1, 1)

        grid.addWidget(QLabel("Search Radius:"), 1, 2)
        self.radius_combo = QComboBox()
        self.radius_combo.addItem("1 km (1,000 m)", 1000)
        self.radius_combo.addItem("2 km (2,000 m)", 2000)
        self.radius_combo.addItem("5 km (5,000 m)", 5000)
        self.radius_combo.addItem("10 km (10,000 m)", 10000)
        self.radius_combo.addItem("25 km (25,000 m)", 25000)
        self.radius_combo.addItem("50 km (50,000 m)", 50000)
        self.radius_combo.setCurrentIndex(2)
        grid.addWidget(self.radius_combo, 1, 3)

        grid.addWidget(QLabel("Max Results:"), 2, 0)
        self.max_results_spin = QSpinBox()
        self.max_results_spin.setRange(5, 60)
        self.max_results_spin.setSingleStep(5)
        self.max_results_spin.setValue(20)
        grid.addWidget(self.max_results_spin, 2, 1)

        self.search_btn = QPushButton("Discover Businesses")
        self.search_btn.setObjectName("PrimaryButton")
        self.search_btn.clicked.connect(self._emit_search)
        grid.addWidget(self.search_btn, 2, 3)

        layout.addWidget(form_card)

        # Progress bar & status
        prog_row = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        prog_row.addWidget(self.progress_bar, 1)

        self.status_label = QLabel("Ready to search.")
        self.status_label.setObjectName("MutedLabel")
        self.status_label.setWordWrap(True)
        prog_row.addWidget(self.status_label)
        layout.addLayout(prog_row)

        # Results + Details splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.results_table = ResultsTableWidget()
        self.details_panel = LeadDetailsPanel()
        self.details_panel.setMinimumWidth(380)

        splitter.addWidget(self.results_table)
        splitter.addWidget(self.details_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, 1)

        self.results_table.lead_selected.connect(self.details_panel.set_lead)

    def set_search_inputs(
        self, location: str, category: str, keyword: str = ""
    ) -> None:
        self.location_input.setText(location)
        idx = self.category_combo.findText(category)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        self.keyword_input.setText(keyword)

    def set_searching(self, active: bool, status_text: str = "") -> None:
        self.search_btn.setEnabled(not active)
        self.progress_bar.setVisible(active)
        if active:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(100)
        if status_text:
            self.status_label.setText(status_text)

    def update_progress(self, current: int, total: int) -> None:
        self.progress_bar.setRange(0, max(1, total))
        self.progress_bar.setValue(current)
        self.status_label.setText(f"Fetched {current} of {total} businesses...")

    def update_provider_status(self, is_mock: bool, badge_text: str, usage_summary: str) -> None:
        self.workspace_mode_badge.setObjectName("MockBadge" if is_mock else "LiveBadge")
        self.workspace_mode_badge.setText(badge_text)
        self.workspace_mode_badge.style().unpolish(self.workspace_mode_badge)
        self.workspace_mode_badge.style().polish(self.workspace_mode_badge)
        self.switch_live_btn.setVisible(is_mock)
        self.api_usage_label.setText(usage_summary)

    def _emit_search(self) -> None:
        location = self.location_input.text().strip()
        keyword = self.keyword_input.text().strip()
        if not location and not keyword:
            self.status_label.setText(
                "Please enter a city/area or custom keyword before searching."
            )
            return
        query = SearchQuery(
            location=location,
            category=self.category_combo.currentText(),
            keyword=keyword,
            radius_meters=self.radius_combo.currentData(),
            max_results=self.max_results_spin.value(),
        )
        self.search_requested.emit(query)
