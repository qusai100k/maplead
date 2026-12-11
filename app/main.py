"""MAPLEAD desktop application entry point."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app import __app_name__
from app.config import default_data_dir, load_config
from app.database.db_manager import DatabaseManager
from app.models.scoring_config import ScoringConfig
from app.services.scoring_engine import LeadScoringEngine
from app.ui.main_window import MainWindow
from app.ui.theme import build_dark_stylesheet
from app.utils.logger import setup_logging


def main() -> int:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    config = load_config(env_file=env_path if env_path.exists() else None)
    logger = setup_logging(
        level=config.log_level,
        log_file=default_data_dir() / "logs" / "maplead.log",
    )
    logger.info("Starting %s (mock_mode=%s)", __app_name__, config.is_mock_mode)

    db = DatabaseManager(config.db_path)
    scoring_engine = LeadScoringEngine(ScoringConfig())

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setStyleSheet(build_dark_stylesheet())

    window = MainWindow(config=config, db=db, scoring_engine=scoring_engine)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
