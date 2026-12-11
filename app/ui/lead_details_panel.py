"""Lead details, score breakdown, coordinates, and CRM management panel."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.models.lead import CONTACT_STATUSES, LeadRecord


class LeadDetailsPanel(QWidget):
    """Displays business info, coordinates, website status, score breakdown, and CRM controls."""

    save_lead_requested = Signal(object)  # LeadRecord
    refresh_details_requested = Signal(str)  # place_id

    def __init__(self) -> None:
        super().__init__()
        self._current_lead: Optional[LeadRecord] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        self._layout = QVBoxLayout(container)
        self._layout.setContentsMargins(14, 10, 14, 14)
        self._layout.setSpacing(12)
        scroll.setWidget(container)

        # Header
        self.name_label = QLabel("Select a lead to inspect")
        self.name_label.setObjectName("SectionTitle")
        self.name_label.setWordWrap(True)
        self._layout.addWidget(self.name_label)

        self.meta_label = QLabel("—")
        self.meta_label.setObjectName("MutedLabel")
        self.meta_label.setWordWrap(True)
        self._layout.addWidget(self.meta_label)

        # Business Information
        info_group = QGroupBox("Business Information")
        info_layout = QVBoxLayout(info_group)
        info_layout.setSpacing(6)

        self.website_status_label = QLabel("Website Status: —")
        self.website_status_label.setWordWrap(True)
        self.website_uri_label = QLabel("Website URL: —")
        self.website_uri_label.setWordWrap(True)
        self.address_label = QLabel("Address: —")
        self.address_label.setWordWrap(True)
        self.coords_label = QLabel("Coordinates: —")
        self.phone_label = QLabel("Phone: —")
        self.rating_label = QLabel("Rating: —")
        self.source_label = QLabel("Source: —")

        for lbl in (
            self.website_status_label,
            self.website_uri_label,
            self.address_label,
            self.coords_label,
            self.phone_label,
            self.rating_label,
            self.source_label,
        ):
            info_layout.addWidget(lbl)

        btn_row = QHBoxLayout()
        self.open_maps_btn = QPushButton("Open in OpenStreetMap")
        self.open_maps_btn.setEnabled(False)
        self.open_maps_btn.clicked.connect(self._open_maps_url)
        btn_row.addWidget(self.open_maps_btn)

        self.refresh_btn = QPushButton("Refresh Details")
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.clicked.connect(self._request_refresh)
        btn_row.addWidget(self.refresh_btn)
        info_layout.addLayout(btn_row)

        self._layout.addWidget(info_group)

        # Score Breakdown
        score_group = QGroupBox("Lead Score Breakdown")
        score_outer = QVBoxLayout(score_group)
        self.total_score_label = QLabel("Score: 0 / 100")
        self.total_score_label.setStyleSheet("font-size: 16px; font-weight: 700;")
        score_outer.addWidget(self.total_score_label)

        self.breakdown_container = QVBoxLayout()
        self.breakdown_container.setSpacing(8)
        score_outer.addLayout(self.breakdown_container)
        self._layout.addWidget(score_group)

        # Lead Management CRM
        crm_group = QGroupBox("Lead Management (Local CRM)")
        crm_layout = QVBoxLayout(crm_group)
        crm_layout.setSpacing(8)

        quick_row = QHBoxLayout()
        self.btn_contacted = QPushButton("Mark Contacted")
        self.btn_interested = QPushButton("Mark Interested")
        self.btn_not_interested = QPushButton("Not Interested")
        self.btn_contacted.clicked.connect(lambda: self._quick_status("Contacted"))
        self.btn_interested.clicked.connect(lambda: self._quick_status("Interested"))
        self.btn_not_interested.clicked.connect(
            lambda: self._quick_status("Not Interested")
        )
        quick_row.addWidget(self.btn_contacted)
        quick_row.addWidget(self.btn_interested)
        quick_row.addWidget(self.btn_not_interested)
        crm_layout.addLayout(quick_row)

        status_row = QHBoxLayout()
        status_row.addWidget(QLabel("Status:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(list(CONTACT_STATUSES))
        status_row.addWidget(self.status_combo, 1)
        crm_layout.addLayout(status_row)

        crm_layout.addWidget(QLabel("Tags (comma-separated):"))
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("e.g., high-priority, restaurant, follow-up")
        crm_layout.addWidget(self.tags_input)

        crm_layout.addWidget(QLabel("Custom Notes:"))
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText("Add outreach notes, decision-maker info, etc.")
        self.notes_edit.setMinimumHeight(90)
        crm_layout.addWidget(self.notes_edit)

        self.save_btn = QPushButton("Save Lead to CRM")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._save_current)
        crm_layout.addWidget(self.save_btn)

        self._layout.addWidget(crm_group)
        self._layout.addStretch()

    def set_lead(self, lead: Optional[LeadRecord]) -> None:
        self._current_lead = lead
        if lead is None:
            self.name_label.setText("Select a lead to inspect")
            self.meta_label.setText("—")
            self.save_btn.setEnabled(False)
            self.open_maps_btn.setEnabled(False)
            self.refresh_btn.setEnabled(False)
            return

        saved_badge = "Saved in CRM" if lead.is_saved else "Unsaved Session Lead"
        self.name_label.setText(lead.display_name)
        self.meta_label.setText(f"{lead.category_label}  •  {saved_badge}  •  {lead.place_id}")

        self.website_status_label.setText(f"Website Status: {lead.website_status}")
        self.website_uri_label.setText(
            f"Website URL: {lead.website_uri or lead.website_status}"
        )
        self.address_label.setText(f"Address: {lead.formatted_address or '—'}")
        self.coords_label.setText(f"Coordinates: {lead.coordinates_text or '—'}")
        self.phone_label.setText(f"Phone: {lead.national_phone_number or '—'}")
        rating_str = (
            f"{lead.rating:.1f} ({lead.user_rating_count or 0} reviews)"
            if lead.rating is not None
            else "N/A (not provided by OpenStreetMap)"
        )
        self.rating_label.setText(f"Rating: {rating_str}")
        self.source_label.setText(f"Source: {lead.source}")

        if "google" in lead.source.lower():
            self.open_maps_btn.setText("Open in Google Maps")
        else:
            self.open_maps_btn.setText("Open in OpenStreetMap")

        self.open_maps_btn.setEnabled(bool(lead.map_url))
        self.refresh_btn.setEnabled(bool(lead.place_id))
        self.save_btn.setEnabled(True)

        # Render score breakdown
        self.total_score_label.setText(f"Score: {lead.lead_score} / 100")
        while self.breakdown_container.count():
            child = self.breakdown_container.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        for factor in lead.score_breakdown:
            row_widget = QWidget()
            row_layout = QVBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(2)

            lbl = QLabel(f"{factor.name}: {factor.points} / {factor.max_points}")
            lbl.setStyleSheet("font-weight: 600; font-size: 12px;")
            bar = QProgressBar()
            bar.setMaximum(max(1, factor.max_points))
            bar.setValue(factor.points)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)

            reason = QLabel(factor.reason)
            reason.setObjectName("MutedLabel")
            reason.setWordWrap(True)
            reason.setStyleSheet("font-size: 11px;")

            row_layout.addWidget(lbl)
            row_layout.addWidget(bar)
            row_layout.addWidget(reason)
            self.breakdown_container.addWidget(row_widget)

        # CRM fields
        idx = self.status_combo.findText(lead.contact_status)
        self.status_combo.setCurrentIndex(max(0, idx))
        self.tags_input.setText(", ".join(lead.tags))
        self.notes_edit.setPlainText(lead.notes)

    def _quick_status(self, status: str) -> None:
        if not self._current_lead:
            return
        idx = self.status_combo.findText(status)
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)
        self._save_current()

    def _save_current(self) -> None:
        if not self._current_lead:
            return
        self._current_lead.contact_status = self.status_combo.currentText()
        self._current_lead.notes = self.notes_edit.toPlainText().strip()
        self._current_lead.tags = [
            t.strip() for t in self.tags_input.text().split(",") if t.strip()
        ]
        self.save_lead_requested.emit(self._current_lead)
        self.set_lead(self._current_lead)

    def _open_maps_url(self) -> None:
        if self._current_lead and self._current_lead.map_url:
            QDesktopServices.openUrl(QUrl(self._current_lead.map_url))

    def _request_refresh(self) -> None:
        if self._current_lead and self._current_lead.place_id:
            self.refresh_details_requested.emit(self._current_lead.place_id)
