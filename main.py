"""
main.py  –  Entry point for Electronics Inventory
"""

import sys
from pathlib import Path

# Ensure the project root is always on sys.path regardless of how the
# script is launched (F5 in VSCode, terminal, double-click, etc.)
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore    import Qt
from PySide6.QtGui     import QFont

import database as db
from ui.main_window import MainWindow
from style          import STYLESHEET


def main():
    db.init_db()

    app = QApplication(sys.argv)
    app.setApplicationName("Inventory Management")
    app.setStyleSheet(STYLESHEET)

    # Slightly nicer default font
    font = QFont("Segoe UI", 10)
    font.setHintingPreference(QFont.PreferFullHinting)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
