"""Main application window coordinating navigation, providers, CRM, and settings."""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app import __app_name__, __version__
from app.config import (
    PROVIDER_GOOGLE_PLACES,
    PROVIDER_MOCK,
    PROVIDER_OPENSTREETMAP,
    AppConfig,
)
from app.database.db_manager import DatabaseManager
from app.models.lead import CONTACT_STATUSES, LeadRecord, SearchQuery
from app.models.scoring_config import ScoringConfig
from app.services.providers import (
    BusinessDataProvider,
    GooglePlacesProvider,
    MockBusinessProvider,
    OpenStreetMapProvider,
)
from app.services.scoring_engine import LeadScoringEngine
from app.ui.dashboard_view import DashboardView
from app.ui.search_workspace_view import SearchWorkspaceView
from app.ui.workers import RefreshDetailsWorker, SearchWorker

logger = logging.getLogger("maplead.main_window")


class SavedLeadsView(QWidget):
    """View for browsing SQLite-persisted CRM leads (keyed by Place / OSM ID)."""

    def __init__(self, db: DatabaseManager) -> None:
        super().__init__()
        self._db = db
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        top = QHBoxLayout()
        title = QLabel("Saved CRM Leads")
        title.setObjectName("SectionTitle")
        top.addWidget(title)
        top.addStretch()

        top.addWidget(QLabel("Filter Status:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", *CONTACT_STATUSES])
        self.status_filter.currentTextChanged.connect(self.refresh)
        top.addWidget(self.status_filter)

        refresh_btn = QPushButton("Reload")
        refresh_btn.clicked.connect(self.refresh)
        top.addWidget(refresh_btn)

        delete_btn = QPushButton("Remove Selected")
        delete_btn.clicked.connect(self._delete_selected)
        top.addWidget(delete_btn)
        layout.addLayout(top)

        policy_note = QLabel(
            "SQLite stores your CRM notes, tags, contact status, and Place/OSM IDs. "
            "Use Search Workspace or 'Refresh Details' to inspect live business fields."
        )
        policy_note.setObjectName("MutedLabel")
        policy_note.setWordWrap(True)
        layout.addWidget(policy_note)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            [
                "Place / OSM ID",
                "Contact Status",
                "Lead Score",
                "Website Status",
                "Tags",
                "Notes",
                "Updated (UTC)",
            ]
        )
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        status = self.status_filter.currentText()
        saved = self._db.list_saved_leads(contact_status=status)
        self.table.setRowCount(len(saved))
        for row_idx, item in enumerate(saved):
            vals = [
                item.place_id,
                item.contact_status,
                str(item.lead_score),
                item.website_status,
                ", ".join(item.tags),
                item.notes,
                item.updated_at,
            ]
            for col_idx, val in enumerate(vals):
                cell = QTableWidgetItem(val)
                if col_idx == 2:
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row_idx, col_idx, cell)

    def _delete_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        place_id = self.table.item(row, 0).text()
        if self._db.delete_saved_lead(place_id):
            self.refresh()


class SettingsView(QWidget):
    """Data provider selection, optional Google API key, mock mode, and scoring weights."""

    _PROVIDER_OPTIONS = [
        ("OpenStreetMap (Overpass API — Free, No API Key)", PROVIDER_OPENSTREETMAP),
        ("Google Places API (New — Optional, Requires Key)", PROVIDER_GOOGLE_PLACES),
        ("Mock Mode (Offline Sample Data)", PROVIDER_MOCK),
    ]

    def __init__(
        self,
        config: AppConfig,
        scoring_config: ScoringConfig,
        on_settings_saved,
    ) -> None:
        super().__init__()
        self._config = config
        self._scoring_config = scoring_config
        self._on_settings_saved = on_settings_saved

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        title = QLabel("Settings & Data Provider Configuration")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        # Provider & API Key group
        api_group = QGroupBox("Business Data Source")
        api_grid = QGridLayout(api_group)
        api_grid.setSpacing(10)

        api_grid.addWidget(QLabel("Primary Data Provider:"), 0, 0)
        self.provider_combo = QComboBox()
        for label, value in self._PROVIDER_OPTIONS:
            self.provider_combo.addItem(label, value)
        current_idx = max(
            0,
            next(
                (
                    i
                    for i, (_, val) in enumerate(self._PROVIDER_OPTIONS)
                    if val == self._config.data_provider
                ),
                0,
            ),
        )
        self.provider_combo.setCurrentIndex(current_idx)
        self.provider_combo.currentIndexChanged.connect(self._update_mode_status_label)
        api_grid.addWidget(self.provider_combo, 0, 1)

        api_grid.addWidget(QLabel("Optional Google Places API Key:"), 1, 0)
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText(
            "Only needed if you switch Primary Data Provider to Google Places API"
        )
        if self._config.google_places_api_key:
            self.api_key_input.setText(self._config.google_places_api_key)
        self.api_key_input.textChanged.connect(self._update_mode_status_label)
        api_grid.addWidget(self.api_key_input, 1, 1)

        self.mock_checkbox = QCheckBox(
            "Force Mock Mode (use offline sample data and avoid network requests)"
        )
        self.mock_checkbox.setChecked(self._config.force_mock_mode)
        self.mock_checkbox.toggled.connect(self._update_mode_status_label)
        api_grid.addWidget(self.mock_checkbox, 2, 0, 1, 2)

        self.masked_label = QLabel(f"Optional Google key: {self._config.masked_api_key}")
        self.masked_label.setObjectName("MutedLabel")
        api_grid.addWidget(self.masked_label, 3, 0, 1, 2)

        self.active_mode_label = QLabel()
        self.active_mode_label.setWordWrap(True)
        api_grid.addWidget(self.active_mode_label, 4, 0, 1, 2)
        self._update_mode_status_label()

        layout.addWidget(api_group)

        # Scoring Weights group
        score_group = QGroupBox("Lead Scoring Weights (0 - 100)")
        score_grid = QGridLayout(score_group)
        score_grid.setSpacing(10)

        self.w_no_web = self._make_weight_spin(self._scoring_config.no_website_weight)
        self.w_rating = self._make_weight_spin(self._scoring_config.rating_weight)
        self.w_reviews = self._make_weight_spin(self._scoring_config.review_count_weight)
        self.w_phone = self._make_weight_spin(self._scoring_config.phone_available_weight)
        self.w_indep = self._make_weight_spin(
            self._scoring_config.independent_indicator_weight
        )
        self.w_comp = self._make_weight_spin(
            self._scoring_config.data_completeness_weight
        )

        rows = [
            ("No Website Listed:", self.w_no_web),
            ("Rating (when available):", self.w_rating),
            ("Review Count (when available):", self.w_reviews),
            ("Available Phone Number:", self.w_phone),
            ("Local Business Indicators:", self.w_indep),
            ("Data Completeness:", self.w_comp),
        ]
        for idx, (label_text, spin) in enumerate(rows):
            score_grid.addWidget(QLabel(label_text), idx, 0)
            score_grid.addWidget(spin, idx, 1)

        layout.addWidget(score_group)

        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save)
        layout.addWidget(save_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()

    def _update_mode_status_label(self) -> None:
        provider = self.provider_combo.currentData()
        has_key = bool(self.api_key_input.text().strip())
        forced = self.mock_checkbox.isChecked()
        if forced or provider == PROVIDER_MOCK:
            self.active_mode_label.setText(
                "Active Mode: MOCK MODE (offline sample data)."
            )
        elif provider == PROVIDER_GOOGLE_PLACES and not has_key:
            self.active_mode_label.setText(
                "Active Mode: MOCK MODE (Google Places selected without an API key; "
                "switch to OpenStreetMap for free live data)."
            )
        elif provider == PROVIDER_GOOGLE_PLACES:
            self.active_mode_label.setText(
                "Active Mode: GOOGLE PLACES API (NEW) — Optional Provider."
            )
        else:
            self.active_mode_label.setText(
                "Active Mode: OPENSTREETMAP (OVERPASS API) — Free live business discovery."
            )

    @staticmethod
    def _make_weight_spin(value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(0, 100)
        spin.setValue(value)
        return spin

    def _save(self) -> None:
        selected_provider = self.provider_combo.currentData()
        self._config.save_local_overrides(
            api_key=self.api_key_input.text().strip(),
            force_mock_mode=self.mock_checkbox.isChecked(),
            data_provider=selected_provider,
        )
        self._scoring_config.no_website_weight = self.w_no_web.value()
        self._scoring_config.rating_weight = self.w_rating.value()
        self._scoring_config.review_count_weight = self.w_reviews.value()
        self._scoring_config.phone_available_weight = self.w_phone.value()
        self._scoring_config.independent_indicator_weight = self.w_indep.value()
        self._scoring_config.data_completeness_weight = self.w_comp.value()

        errors = self._scoring_config.validate() + self._config.validate()
        if errors:
            QMessageBox.warning(self, "Validation Warning", "\n".join(errors))
            return

        self.masked_label.setText(f"Optional Google key: {self._config.masked_api_key}")
        self._update_mode_status_label()
        self._on_settings_saved()
        QMessageBox.information(self, "Settings Saved", "Configuration updated.")


class MainWindow(QMainWindow):
    """Primary MAPLEAD desktop window."""

    def __init__(
        self,
        config: AppConfig,
        db: DatabaseManager,
        scoring_engine: LeadScoringEngine,
    ) -> None:
        super().__init__()
        self.config = config
        self.db = db
        self.scoring_engine = scoring_engine

        self._providers: Dict[str, BusinessDataProvider] = {
            PROVIDER_OPENSTREETMAP: OpenStreetMapProvider(config),
            PROVIDER_GOOGLE_PLACES: GooglePlacesProvider(config),
            PROVIDER_MOCK: MockBusinessProvider(),
        }

        self._session_leads: List[LeadRecord] = []
        self._session_lead_map: Dict[str, LeadRecord] = {}
        self._active_worker: Optional[SearchWorker] = None
        self._refresh_worker: Optional[RefreshDetailsWorker] = None

        self.setWindowTitle(f"{__app_name__} v{__version__} — OpenStreetMap Lead Discovery")
        self.resize(1360, 840)

        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Left Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 18, 0, 16)
        side_layout.setSpacing(4)

        brand_box = QWidget()
        brand_layout = QVBoxLayout(brand_box)
        brand_layout.setContentsMargins(18, 0, 18, 16)
        brand_title = QLabel(__app_name__)
        brand_title.setObjectName("BrandTitle")
        brand_sub = QLabel("Agency Lead Discovery")
        brand_sub.setObjectName("BrandSubtitle")
        brand_layout.addWidget(brand_title)
        brand_layout.addWidget(brand_sub)
        side_layout.addWidget(brand_box)

        self.nav_buttons: List[QPushButton] = []
        for idx, label in enumerate(
            ["Dashboard", "Search Workspace", "Saved Leads", "Settings"]
        ):
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            side_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        side_layout.addStretch()

        self.mode_badge = QLabel()
        self.mode_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_wrap = QWidget()
        badge_layout = QVBoxLayout(badge_wrap)
        badge_layout.setContentsMargins(16, 0, 16, 0)
        badge_layout.addWidget(self.mode_badge)
        side_layout.addWidget(badge_wrap)

        root_layout.addWidget(sidebar)

        # Main stacked pages
        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView()
        self.search_view = SearchWorkspaceView()
        self.saved_view = SavedLeadsView(self.db)
        self.settings_view = SettingsView(
            self.config, self.scoring_engine.config, self._on_settings_updated
        )

        self.stack.addWidget(self.dashboard_view)
        self.stack.addWidget(self.search_view)
        self.stack.addWidget(self.saved_view)
        self.stack.addWidget(self.settings_view)
        root_layout.addWidget(self.stack, 1)

        # Wire signals
        self.dashboard_view.open_search_requested.connect(lambda: self._switch_page(1))
        self.dashboard_view.rerun_search_requested.connect(self._rerun_from_history)
        self.search_view.search_requested.connect(self._start_search)
        self.search_view.switch_to_osm_requested.connect(self._switch_to_live_osm)
        self.search_view.details_panel.save_lead_requested.connect(self._save_lead)
        self.search_view.details_panel.refresh_details_requested.connect(
            self._refresh_lead_details
        )

        self._update_mode_badge()
        self._refresh_dashboard()
        self._switch_page(0)

    def _active_provider(self) -> BusinessDataProvider:
        return self._providers[self.config.effective_provider]

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 0:
            self._refresh_dashboard()
        elif index == 2:
            self.saved_view.refresh()

    def _update_mode_badge(self) -> None:
        provider_id = self.config.effective_provider
        provider = self._active_provider()
        is_mock = provider_id == PROVIDER_MOCK

        if is_mock:
            badge_text = "MOCK MODE (Offline)"
        elif provider_id == PROVIDER_GOOGLE_PLACES:
            badge_text = "GOOGLE PLACES (OPTIONAL)"
        else:
            badge_text = "OPENSTREETMAP (FREE)"

        self.mode_badge.setObjectName("MockBadge" if is_mock else "LiveBadge")
        self.mode_badge.setText(badge_text)
        self.mode_badge.style().unpolish(self.mode_badge)
        self.mode_badge.style().polish(self.mode_badge)

        self.search_view.update_provider_status(
            is_mock=is_mock,
            badge_text=badge_text,
            usage_summary=provider.get_usage_summary(),
        )

    def _switch_to_live_osm(self) -> None:
        self.config.save_local_overrides(
            force_mock_mode=False,
            data_provider=PROVIDER_OPENSTREETMAP,
        )
        self.settings_view.mock_checkbox.setChecked(False)
        self.settings_view.provider_combo.setCurrentIndex(0)
        self._update_mode_badge()

    def _on_settings_updated(self) -> None:
        self._update_mode_badge()
        if self._session_leads:
            self.scoring_engine.score_batch(self._session_leads)
            self.search_view.results_table.refresh_view()
            self._refresh_dashboard()

    def _rerun_from_history(self, location: str, category: str, keyword: str) -> None:
        self.search_view.set_search_inputs(location, category, keyword)
        self._switch_page(1)

    def _clear_active_worker(self) -> None:
        worker = self._active_worker
        self._active_worker = None
        if worker is not None:
            worker.deleteLater()

    def _clear_refresh_worker(self) -> None:
        worker = self._refresh_worker
        self._refresh_worker = None
        if worker is not None:
            worker.deleteLater()

    def _start_search(self, query: SearchQuery) -> None:
        if self._active_worker is not None:
            try:
                if self._active_worker.isRunning():
                    return
            except RuntimeError:
                self._active_worker = None

        provider = self._active_provider()
        logger.info(
            "Starting search (provider=%s, category=%r, location=%r, keyword=%r, max=%d)",
            provider.provider_id,
            query.category,
            query.location,
            query.keyword,
            query.max_results,
        )
        self.search_view.set_searching(
            True, f"Searching {provider.display_name}..."
        )

        worker = SearchWorker(provider, self.scoring_engine, query)
        self._active_worker = worker
        worker.progress.connect(self.search_view.update_progress)
        worker.completed.connect(
            lambda leads, q=query: self._on_search_completed(q, leads)
        )
        worker.failed.connect(self._on_search_failed)
        worker.finished.connect(self._clear_active_worker)
        worker.start()

    def _on_search_completed(
        self, query: SearchQuery, leads: List[LeadRecord]
    ) -> None:
        logger.info("Search completed with %d result(s).", len(leads))
        self.db.merge_crm_state(leads)
        self.db.record_search_history(
            location=query.location,
            category=query.category,
            keyword=query.keyword,
            radius_meters=query.radius_meters,
            leads=leads,
            is_mock=self.config.is_mock_mode,
        )
        self._session_leads = leads
        self._session_lead_map = {l.place_id: l for l in leads}

        self.search_view.results_table.set_leads(leads)
        if not leads:
            kw_hint = f" and keyword '{query.keyword}'" if query.keyword.strip() else ""
            msg = (
                f"No businesses matched category '{query.category}'{kw_hint} in '{query.location}'. "
                "Try expanding the search radius, clearing the keyword, or selecting 'All Business Categories'."
            )
            self.search_view.set_searching(False, msg)
            QMessageBox.information(self, "No Results Found", msg)
        else:
            self.search_view.set_searching(
                False, f"Found {len(leads)} business(es)."
            )
        self._update_mode_badge()
        self._refresh_dashboard()

    def _on_search_failed(self, error_message: str) -> None:
        logger.error("Search failed: %s", error_message)
        self.search_view.set_searching(False, f"Search failed: {error_message}")
        self._update_mode_badge()
        QMessageBox.critical(self, "Search Error", error_message)

    def _save_lead(self, lead: LeadRecord) -> None:
        self.db.save_lead(lead)
        self.search_view.results_table.refresh_view()
        self._refresh_dashboard()

    def _refresh_lead_details(self, place_id: str) -> None:
        if self._refresh_worker is not None:
            try:
                if self._refresh_worker.isRunning():
                    return
            except RuntimeError:
                self._refresh_worker = None
        provider = self._active_provider()
        worker = RefreshDetailsWorker(provider, self.scoring_engine, place_id)
        self._refresh_worker = worker
        worker.completed.connect(self._on_refresh_completed)
        worker.failed.connect(
            lambda msg: QMessageBox.warning(self, "Refresh Failed", msg)
        )
        worker.finished.connect(self._clear_refresh_worker)
        worker.start()

    def _on_refresh_completed(self, refreshed: LeadRecord) -> None:
        self.db.merge_crm_state([refreshed])
        for idx, existing in enumerate(self._session_leads):
            if existing.place_id == refreshed.place_id:
                self._session_leads[idx] = refreshed
                break
        self._session_lead_map[refreshed.place_id] = refreshed
        self.search_view.results_table.refresh_view()
        self.search_view.details_panel.set_lead(refreshed)
        self._update_mode_badge()

    def _refresh_dashboard(self) -> None:
        self.dashboard_view.update_metrics(
            session_leads=self._session_leads,
            crm_stats=self.db.get_saved_summary_stats(),
            recent_searches=self.db.get_recent_searches(limit=15),
        )

    def closeEvent(self, event) -> None:
        self.db.close()
        super().closeEvent(event)
