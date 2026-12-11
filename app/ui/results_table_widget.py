"""Sortable, filterable, paginated results table with multi-lead selection and CSV export."""

from __future__ import annotations

from pathlib import Path
from typing import List, Set

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models.lead import (
    CONTACT_STATUSES,
    WEBSITE_STATUS_MISSING,
    WEBSITE_STATUS_MISSING_OSM,
    WEBSITE_STATUS_PRESENT,
    LeadRecord,
)
from app.services.csv_exporter import export_leads_to_csv
from app.ui.theme import ACCENT_PRIMARY, SUCCESS_COLOR, TEXT_MUTED


class _NumericTableItem(QTableWidgetItem):
    """QTableWidgetItem that sorts numerically using UserRole."""

    def __lt__(self, other: QTableWidgetItem) -> bool:
        a = self.data(Qt.ItemDataRole.UserRole)
        b = other.data(Qt.ItemDataRole.UserRole)
        if a is not None and b is not None:
            return float(a) < float(b)
        return super().__lt__(other)


class ResultsTableWidget(QWidget):
    """Interactive table for discovered leads with filtering, sorting, pagination, and export."""

    lead_selected = Signal(object)  # LeadRecord

    COLUMNS = [
        "Select",
        "Business Name",
        "Category",
        "Address",
        "Coordinates",
        "Phone",
        "Rating",
        "Website Status",
        "Lead Score",
        "Map URL",
    ]

    def __init__(self) -> None:
        super().__init__()
        self._all_leads: List[LeadRecord] = []
        self._filtered_leads: List[LeadRecord] = []
        self._selected_place_ids: Set[str] = set()
        self._page = 1
        self._page_size = 25
        self._populating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Filter bar
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search within results (name, address, phone)...")
        self.search_input.textChanged.connect(self._on_filter_changed)
        filter_row.addWidget(self.search_input, 2)

        self.website_filter = QComboBox()
        self.website_filter.addItems(
            [
                "All Website Statuses",
                "No Website Listed (Any)",
                WEBSITE_STATUS_MISSING_OSM,
                WEBSITE_STATUS_MISSING,
                WEBSITE_STATUS_PRESENT,
            ]
        )
        self.website_filter.currentIndexChanged.connect(self._on_filter_changed)
        filter_row.addWidget(self.website_filter)

        self.crm_filter = QComboBox()
        self.crm_filter.addItems(["All CRM", "Saved Only", *CONTACT_STATUSES])
        self.crm_filter.currentIndexChanged.connect(self._on_filter_changed)
        filter_row.addWidget(self.crm_filter)

        filter_row.addWidget(QLabel("Min Score:"))
        self.min_score_spin = QSpinBox()
        self.min_score_spin.setRange(0, 100)
        self.min_score_spin.setSingleStep(5)
        self.min_score_spin.valueChanged.connect(self._on_filter_changed)
        filter_row.addWidget(self.min_score_spin)

        layout.addLayout(filter_row)

        # Action & Export bar
        action_row = QHBoxLayout()
        action_row.setSpacing(8)

        self.select_all_btn = QPushButton("Select All Visible")
        self.select_all_btn.clicked.connect(self._select_all_visible)
        action_row.addWidget(self.select_all_btn)

        self.clear_sel_btn = QPushButton("Clear Selection")
        self.clear_sel_btn.clicked.connect(self._clear_selection)
        action_row.addWidget(self.clear_sel_btn)

        self.selection_count_label = QLabel("0 selected")
        self.selection_count_label.setObjectName("MutedLabel")
        action_row.addWidget(self.selection_count_label)
        action_row.addStretch()

        self.export_selected_btn = QPushButton("Export Selected CSV")
        self.export_selected_btn.clicked.connect(self._export_selected)
        action_row.addWidget(self.export_selected_btn)

        self.export_filtered_btn = QPushButton("Export Filtered CSV")
        self.export_filtered_btn.setObjectName("SecondaryAccentButton")
        self.export_filtered_btn.clicked.connect(self._export_filtered)
        action_row.addWidget(self.export_filtered_btn)

        layout.addLayout(action_row)

        # Main Table
        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self.table.setColumnWidth(0, 56)
        self.table.setColumnWidth(1, 185)
        self.table.setColumnWidth(2, 115)
        self.table.setColumnWidth(3, 195)
        self.table.setColumnWidth(4, 145)
        self.table.setColumnWidth(5, 115)
        self.table.setColumnWidth(6, 70)
        self.table.setColumnWidth(7, 195)
        self.table.setColumnWidth(8, 80)

        self.table.itemChanged.connect(self._on_item_changed)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        layout.addWidget(self.table, 1)

        # Pagination bar
        page_row = QHBoxLayout()
        self.results_summary_label = QLabel("0 results")
        self.results_summary_label.setObjectName("MutedLabel")
        page_row.addWidget(self.results_summary_label)
        page_row.addStretch()

        page_row.addWidget(QLabel("Per page:"))
        self.page_size_combo = QComboBox()
        self.page_size_combo.addItems(["25", "50", "100"])
        self.page_size_combo.currentTextChanged.connect(self._on_page_size_changed)
        page_row.addWidget(self.page_size_combo)

        self.prev_btn = QPushButton("Prev")
        self.prev_btn.clicked.connect(self._prev_page)
        page_row.addWidget(self.prev_btn)

        self.page_label = QLabel("Page 1 of 1")
        page_row.addWidget(self.page_label)

        self.next_btn = QPushButton("Next")
        self.next_btn.clicked.connect(self._next_page)
        page_row.addWidget(self.next_btn)

        layout.addLayout(page_row)

    def set_leads(self, leads: List[LeadRecord]) -> None:
        self._all_leads = list(leads)
        self._selected_place_ids.clear()
        self._page = 1
        self._apply_filters()

    def refresh_view(self) -> None:
        self._apply_filters()

    def _on_filter_changed(self) -> None:
        self._page = 1
        self._apply_filters()

    def _on_page_size_changed(self, text: str) -> None:
        self._page_size = int(text)
        self._page = 1
        self._render_page()

    def _apply_filters(self) -> None:
        query = self.search_input.text().strip().lower()
        web_filter = self.website_filter.currentText()
        crm_filter = self.crm_filter.currentText()
        min_score = self.min_score_spin.value()

        filtered: List[LeadRecord] = []
        for lead in self._all_leads:
            if lead.lead_score < min_score:
                continue
            if web_filter == "No Website Listed (Any)" and lead.has_website_listed:
                continue
            elif (
                web_filter not in ("All Website Statuses", "No Website Listed (Any)")
                and lead.website_status != web_filter
            ):
                continue
            if crm_filter == "Saved Only" and not lead.is_saved:
                continue
            if crm_filter in CONTACT_STATUSES and lead.contact_status != crm_filter:
                continue
            if query:
                haystack = " ".join(
                    [
                        lead.display_name,
                        lead.category_label,
                        lead.formatted_address,
                        lead.coordinates_text,
                        lead.national_phone_number,
                        lead.notes,
                    ]
                ).lower()
                if query not in haystack:
                    continue
            filtered.append(lead)

        self._filtered_leads = filtered
        self._render_page()

    def _render_page(self) -> None:
        total = len(self._filtered_leads)
        total_pages = max(1, (total + self._page_size - 1) // self._page_size)
        self._page = max(1, min(self._page, total_pages))

        start = (self._page - 1) * self._page_size
        end = start + self._page_size
        page_items = self._filtered_leads[start:end]

        self._populating = True
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(page_items))

        for row_idx, lead in enumerate(page_items):
            # 0: Checkbox
            chk_item = QTableWidgetItem()
            chk_item.setFlags(
                Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
            )
            chk_item.setCheckState(
                Qt.CheckState.Checked
                if lead.place_id in self._selected_place_ids
                else Qt.CheckState.Unchecked
            )
            chk_item.setData(Qt.ItemDataRole.UserRole, lead.place_id)
            self.table.setItem(row_idx, 0, chk_item)

            # 1: Business Name
            name_text = f"★ {lead.display_name}" if lead.is_saved else lead.display_name
            name_item = QTableWidgetItem(name_text)
            name_item.setData(Qt.ItemDataRole.UserRole, lead)
            self.table.setItem(row_idx, 1, name_item)

            # 2: Category
            self.table.setItem(row_idx, 2, QTableWidgetItem(lead.category_label))

            # 3: Address
            self.table.setItem(row_idx, 3, QTableWidgetItem(lead.formatted_address or "—"))

            # 4: Coordinates
            self.table.setItem(row_idx, 4, QTableWidgetItem(lead.coordinates_text or "—"))

            # 5: Phone
            self.table.setItem(
                row_idx, 5, QTableWidgetItem(lead.national_phone_number or "—")
            )

            # 6: Rating
            rating_item = _NumericTableItem(
                f"{lead.rating:.1f}" if lead.rating is not None else "—"
            )
            rating_item.setData(
                Qt.ItemDataRole.UserRole,
                lead.rating if lead.rating is not None else -1.0,
            )
            rating_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row_idx, 6, rating_item)

            # 7: Website Status
            web_item = QTableWidgetItem(lead.website_status)
            if not lead.has_website_listed:
                web_item.setForeground(QColor("#F0883E"))
            else:
                web_item.setForeground(QColor(SUCCESS_COLOR))
            self.table.setItem(row_idx, 7, web_item)

            # 8: Lead Score
            score_item = _NumericTableItem(str(lead.lead_score))
            score_item.setData(Qt.ItemDataRole.UserRole, lead.lead_score)
            score_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if lead.lead_score >= 75:
                score_item.setForeground(QColor("#7EE787"))
            elif lead.lead_score >= 50:
                score_item.setForeground(QColor("#E6E9EE"))
            else:
                score_item.setForeground(QColor(TEXT_MUTED))
            self.table.setItem(row_idx, 8, score_item)

            # 9: Map URL (OpenStreetMap / Google Maps)
            url_item = QTableWidgetItem(lead.map_url or "—")
            url_item.setForeground(
                QColor(ACCENT_PRIMARY if lead.map_url else TEXT_MUTED)
            )
            self.table.setItem(row_idx, 9, url_item)

        self.table.setSortingEnabled(True)
        self._populating = False

        if self._all_leads and total == 0:
            self.results_summary_label.setText(
                f"0 of {len(self._all_leads)} leads match your active table filters."
            )
        else:
            self.results_summary_label.setText(
                f"Showing {len(page_items)} of {total} filtered leads ({len(self._all_leads)} total)"
            )
        self.page_label.setText(f"Page {self._page} of {total_pages}")
        self.prev_btn.setEnabled(self._page > 1)
        self.next_btn.setEnabled(self._page < total_pages)
        self._update_selection_label()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._populating or item.column() != 0:
            return
        place_id = item.data(Qt.ItemDataRole.UserRole)
        if not place_id:
            return
        if item.checkState() == Qt.CheckState.Checked:
            self._selected_place_ids.add(place_id)
        else:
            self._selected_place_ids.discard(place_id)
        self._update_selection_label()

    def _on_row_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        item = self.table.item(row, 1)
        if item:
            lead = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(lead, LeadRecord):
                self.lead_selected.emit(lead)

    def _on_cell_double_clicked(self, row: int, col: int) -> None:
        if col == 9:
            url_item = self.table.item(row, 9)
            if url_item and url_item.text().startswith("http"):
                QDesktopServices.openUrl(QUrl(url_item.text()))

    def _select_all_visible(self) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                item.setCheckState(Qt.CheckState.Checked)

    def _clear_selection(self) -> None:
        self._selected_place_ids.clear()
        self._populating = True
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                item.setCheckState(Qt.CheckState.Unchecked)
        self._populating = False
        self._update_selection_label()

    def _update_selection_label(self) -> None:
        self.selection_count_label.setText(f"{len(self._selected_place_ids)} selected")

    def _prev_page(self) -> None:
        if self._page > 1:
            self._page -= 1
            self._render_page()

    def _next_page(self) -> None:
        self._page += 1
        self._render_page()

    def _export_selected(self) -> None:
        selected = [
            l for l in self._all_leads if l.place_id in self._selected_place_ids
        ]
        if not selected:
            QMessageBox.information(
                self, "No Leads Selected", "Check one or more leads in the table first."
            )
            return
        self._prompt_and_export(selected, "maplead_selected.csv")

    def _export_filtered(self) -> None:
        if not self._filtered_leads:
            QMessageBox.information(
                self, "No Filtered Leads", "There are no filtered leads to export."
            )
            return
        self._prompt_and_export(self._filtered_leads, "maplead_filtered.csv")

    def _prompt_and_export(self, leads: List[LeadRecord], default_name: str) -> None:
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Leads to CSV (UTF-8)",
            default_name,
            "CSV Files (*.csv)",
        )
        if not file_path:
            return
        count = export_leads_to_csv(leads, Path(file_path))
        QMessageBox.information(
            self,
            "Export Complete",
            f"Exported {count} lead(s) to:\n{file_path}",
        )
