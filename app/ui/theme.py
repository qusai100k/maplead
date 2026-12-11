"""Dark professional theme constants and QSS stylesheet for MAPLEAD."""

BG_PRIMARY = "#09090C"
BG_SECONDARY = "#121218"
BG_ELEVATED = "#1A1A22"
BORDER_SUBTLE = "#262632"
ACCENT_PRIMARY = "#8B1E2D"
ACCENT_HOVER = "#A62638"
ACCENT_SECONDARY = "#410B13"
TEXT_PRIMARY = "#E6E9EE"
TEXT_MUTED = "#9AA1B2"
SUCCESS_COLOR = "#2EA043"
WARNING_COLOR = "#D29922"


def build_dark_stylesheet() -> str:
    """Return the complete QSS dark theme for MAPLEAD."""
    return f"""
    QMainWindow, QDialog, QWidget {{
        background-color: {BG_PRIMARY};
        color: {TEXT_PRIMARY};
        font-family: "Segoe UI", "Inter", Arial, sans-serif;
        font-size: 13px;
    }}

    QFrame#Sidebar {{
        background-color: {BG_SECONDARY};
        border-right: 1px solid {BORDER_SUBTLE};
    }}

    QFrame#Card, QGroupBox {{
        background-color: {BG_SECONDARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 8px;
    }}

    QGroupBox {{
        margin-top: 10px;
        padding-top: 14px;
        font-weight: 600;
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        color: {TEXT_PRIMARY};
    }}

    QLabel#BrandTitle {{
        font-size: 20px;
        font-weight: 700;
        letter-spacing: 2px;
        color: {TEXT_PRIMARY};
    }}

    QLabel#BrandSubtitle {{
        font-size: 11px;
        color: {TEXT_MUTED};
    }}

    QLabel#SectionTitle {{
        font-size: 18px;
        font-weight: 600;
        color: {TEXT_PRIMARY};
    }}

    QLabel#KpiValue {{
        font-size: 26px;
        font-weight: 700;
        color: {TEXT_PRIMARY};
    }}

    QLabel#KpiLabel {{
        font-size: 12px;
        color: {TEXT_MUTED};
    }}

    QLabel#MutedLabel {{
        color: {TEXT_MUTED};
    }}

    QLabel#MockBadge {{
        background-color: {ACCENT_SECONDARY};
        color: {TEXT_PRIMARY};
        border: 1px solid {ACCENT_PRIMARY};
        border-radius: 4px;
        padding: 3px 8px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel#LiveBadge {{
        background-color: #132F1E;
        color: #7EE787;
        border: 1px solid {SUCCESS_COLOR};
        border-radius: 4px;
        padding: 3px 8px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton {{
        background-color: {BG_ELEVATED};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 6px;
        padding: 7px 14px;
        font-weight: 500;
    }}

    QPushButton:hover {{
        border-color: {ACCENT_PRIMARY};
        background-color: #20202A;
    }}

    QPushButton:disabled {{
        color: {TEXT_MUTED};
        background-color: {BG_SECONDARY};
    }}

    QPushButton#PrimaryButton {{
        background-color: {ACCENT_PRIMARY};
        border: 1px solid {ACCENT_PRIMARY};
        color: {TEXT_PRIMARY};
        font-weight: 600;
    }}

    QPushButton#PrimaryButton:hover {{
        background-color: {ACCENT_HOVER};
        border-color: {ACCENT_HOVER};
    }}

    QPushButton#SecondaryAccentButton {{
        background-color: {ACCENT_SECONDARY};
        border: 1px solid {ACCENT_PRIMARY};
        color: {TEXT_PRIMARY};
    }}

    QPushButton#NavButton {{
        background-color: transparent;
        border: none;
        border-left: 3px solid transparent;
        border-radius: 0px;
        text-align: left;
        padding: 11px 16px;
        font-size: 13px;
        color: {TEXT_MUTED};
    }}

    QPushButton#NavButton:hover {{
        background-color: {BG_ELEVATED};
        color: {TEXT_PRIMARY};
    }}

    QPushButton#NavButton[active="true"] {{
        background-color: {ACCENT_SECONDARY};
        border-left: 3px solid {ACCENT_PRIMARY};
        color: {TEXT_PRIMARY};
        font-weight: 600;
    }}

    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
        background-color: {BG_PRIMARY};
        color: {TEXT_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 6px;
        padding: 6px 10px;
        selection-background-color: {ACCENT_PRIMARY};
    }}

    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{
        border-color: {ACCENT_PRIMARY};
    }}

    QTableWidget {{
        background-color: {BG_SECONDARY};
        alternate-background-color: #15151D;
        gridline-color: {BORDER_SUBTLE};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 6px;
        selection-background-color: {ACCENT_SECONDARY};
        selection-color: {TEXT_PRIMARY};
    }}

    QHeaderView::section {{
        background-color: {BG_ELEVATED};
        color: {TEXT_PRIMARY};
        border: none;
        border-bottom: 1px solid {BORDER_SUBTLE};
        border-right: 1px solid {BORDER_SUBTLE};
        padding: 7px 8px;
        font-weight: 600;
    }}

    QProgressBar {{
        background-color: {BG_PRIMARY};
        border: 1px solid {BORDER_SUBTLE};
        border-radius: 4px;
        text-align: center;
        height: 16px;
    }}

    QProgressBar::chunk {{
        background-color: {ACCENT_PRIMARY};
        border-radius: 3px;
    }}

    QSplitter::handle {{
        background-color: {BORDER_SUBTLE};
        width: 2px;
    }}

    QScrollBar:vertical {{
        background: {BG_PRIMARY};
        width: 10px;
    }}

    QScrollBar::handle:vertical {{
        background: {BORDER_SUBTLE};
        border-radius: 5px;
        min-height: 24px;
    }}
    """
