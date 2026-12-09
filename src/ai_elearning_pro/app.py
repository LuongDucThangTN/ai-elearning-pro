"""Điểm khởi động AI E-LEARNING PRO."""
from __future__ import annotations

import logging
import sys


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from .infra.config import AppConfig
    from .infra.logging_setup import setup_logging
    from .infra.paths import app_data_dir
    from .ui.main_window import MainWindow

    log_file = setup_logging(app_data_dir() / "logs")
    logging.getLogger(__name__).info("Khởi động AI E-LEARNING PRO, nhật ký: %s", log_file)
    config = AppConfig.load()
    app = QApplication(sys.argv)
    app.setApplicationName("AI E-LEARNING PRO")
    app.setStyle("Fusion")
    win = MainWindow(config)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
