#!/usr/bin/env python3
"""
Silica Assistant Desktop - Main Entry Point

Desktop port of Silica Assistant Android app with PySide6 GUI.
Run: python -m silica_assistant
"""

import sys
import logging
import os

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("silica")


def main():
    from PySide6.QtWidgets import QApplication
    from silica_assistant.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Silica Assistant")
    app.setOrganizationName("Silica")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
