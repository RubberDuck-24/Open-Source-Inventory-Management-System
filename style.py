"""
style.py  –  LinkedIn-inspired theme
White/light grey backgrounds · #0A66C2 blue · Clean, airy, professional
"""

STYLESHEET = """
/* ── Global ─────────────────────────────────────────────────────────────── */
* {
    font-family: "Segoe UI", "Ubuntu", sans-serif;
    font-size: 13px;
    color: #1C1E21;
    outline: none;
}

QMainWindow, QDialog {
    background-color: #F3F2EF;
}

QWidget {
    background-color: #F3F2EF;
}

/* ── Sidebar ─────────────────────────────────────────────────────────────── */
#sidebar {
    background-color: #FFFFFF;
    border-right: 1px solid #E0DDD8;
    min-width: 220px;
    max-width: 260px;
}

#sidebar_title {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 2px;
    color: #666666;
    padding: 16px 16px 8px 16px;
    text-transform: uppercase;
}

QTreeWidget {
    background-color: #FFFFFF;
    border: none;
    padding: 4px;
}

QTreeWidget::item {
    padding: 6px 8px;
    border-radius: 4px;
    color: #333333;
}

QTreeWidget::item:hover {
    background-color: #EEF3FB;
    color: #0A66C2;
}

QTreeWidget::item:selected {
    background-color: #EEF3FB;
    color: #0A66C2;
    font-weight: 600;
}

QTreeWidget::branch {
    background: transparent;
}

/* ── Top bar ─────────────────────────────────────────────────────────────── */
#topbar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E0DDD8;
    padding: 8px 12px;
}

/* ── Search ──────────────────────────────────────────────────────────────── */
QLineEdit#search_box {
    background-color: #EEF3FB;
    border: 1px solid #C8D8EE;
    border-radius: 6px;
    padding: 7px 12px 7px 34px;
    font-size: 13px;
    color: #1C1E21;
    min-width: 280px;
}

QLineEdit#search_box:focus {
    border-color: #0A66C2;
    background-color: #FFFFFF;
}

/* ── Buttons ─────────────────────────────────────────────────────────────── */
QPushButton {
    background-color: #0A66C2;
    color: #FFFFFF;
    border: none;
    border-radius: 16px;
    padding: 7px 20px;
    font-weight: 700;
    font-size: 13px;
}

QPushButton:hover {
    background-color: #004182;
}

QPushButton:pressed {
    background-color: #003375;
}

QPushButton#btn_danger {
    background-color: #FFFFFF;
    color: #CC1016;
    border: 1.5px solid #CC1016;
    border-radius: 16px;
}

QPushButton#btn_danger:hover {
    background-color: #FFF0F0;
}

QPushButton#btn_secondary {
    background-color: #FFFFFF;
    color: #0A66C2;
    border: 1.5px solid #0A66C2;
    border-radius: 16px;
}

QPushButton#btn_secondary:hover {
    background-color: #EEF3FB;
}

QPushButton#btn_icon {
    background: transparent;
    border: none;
    padding: 4px;
    color: #666666;
    border-radius: 4px;
}

QPushButton#btn_icon:hover {
    color: #0A66C2;
    background-color: #EEF3FB;
}

/* ── Parts table ─────────────────────────────────────────────────────────── */
QTableWidget {
    background-color: #FFFFFF;
    border: none;
    gridline-color: #F3F2EF;
    selection-background-color: #EEF3FB;
    alternate-background-color: #FAFAFA;
}

QTableWidget::item {
    padding: 8px 10px;
    border-bottom: 1px solid #F0EEEA;
    color: #1C1E21;
}

QTableWidget::item:selected {
    background-color: #EEF3FB;
    color: #0A66C2;
}

QTableWidget::item:hover {
    background-color: #F5F5F5;
}

QHeaderView {
    background-color: #FFFFFF;
}

QHeaderView::section {
    background-color: #FFFFFF;
    color: #666666;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.8px;
    padding: 10px 10px;
    border: none;
    border-bottom: 2px solid #E0DDD8;
    text-transform: uppercase;
}

QHeaderView::section:hover {
    background-color: #F5F5F5;
    color: #0A66C2;
}

/* ── Detail panel ────────────────────────────────────────────────────────── */
#detail_panel {
    background-color: #FFFFFF;
    border-left: 1px solid #E0DDD8;
    min-width: 300px;
    max-width: 340px;
}

#detail_panel QLabel#part_name_label {
    font-size: 16px;
    font-weight: 700;
    color: #1C1E21;
    padding: 4px 0px;
}

#detail_panel QLabel#field_label {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    color: #888888;
    text-transform: uppercase;
}

#detail_panel QLabel#field_value {
    color: #333333;
    font-size: 13px;
    padding-bottom: 4px;
}

#image_frame {
    background-color: #F3F2EF;
    border: 1px solid #E0DDD8;
    border-radius: 8px;
}

/* ── Form fields ─────────────────────────────────────────────────────────── */
QLineEdit, QTextEdit, QSpinBox, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #CCCCCC;
    border-radius: 4px;
    padding: 8px 10px;
    color: #1C1E21;
    selection-background-color: #0A66C2;
    selection-color: #FFFFFF;
}

QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #0A66C2;
    border-width: 2px;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #CCCCCC;
    selection-background-color: #EEF3FB;
    selection-color: #0A66C2;
}

QSpinBox::up-button, QSpinBox::down-button {
    background-color: #F3F2EF;
    border: none;
    width: 18px;
}

QLabel {
    background: transparent;
    color: #1C1E21;
}

QCheckBox {
    spacing: 8px;
    background: transparent;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #999999;
    border-radius: 3px;
    background-color: #FFFFFF;
}

QCheckBox::indicator:hover {
    border-color: #0A66C2;
}

QCheckBox::indicator:checked {
    background-color: #0A66C2;
    border-color: #0A66C2;
}

/* ── Scroll bars ─────────────────────────────────────────────────────────── */
QScrollBar:vertical {
    background: #F3F2EF;
    width: 8px;
    border: none;
}

QScrollBar::handle:vertical {
    background: #CCCCCC;
    border-radius: 4px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background: #0A66C2;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: #F3F2EF;
    height: 8px;
}

QScrollBar::handle:horizontal {
    background: #CCCCCC;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background: #0A66C2;
}

/* ── Status bar ──────────────────────────────────────────────────────────── */
QStatusBar {
    background-color: #FFFFFF;
    color: #888888;
    font-size: 11px;
    border-top: 1px solid #E0DDD8;
}

/* ── Tabs ────────────────────────────────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #E0DDD8;
    background-color: #FFFFFF;
}

QTabBar::tab {
    background-color: #F3F2EF;
    color: #666666;
    padding: 8px 20px;
    border: 1px solid #E0DDD8;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #0A66C2;
    font-weight: 700;
}

QTabBar::tab:hover {
    background-color: #EEF3FB;
    color: #0A66C2;
}

/* ── Splitter ────────────────────────────────────────────────────────────── */
QSplitter::handle {
    background-color: #E0DDD8;
    width: 1px;
    height: 1px;
}

/* ── Menus ───────────────────────────────────────────────────────────────── */
QFrame[frameShape="4"], QFrame[frameShape="5"] {
    color: #E0DDD8;
}

QMenu {
    background-color: #FFFFFF;
    border: 1px solid #E0DDD8;
    border-radius: 4px;
    padding: 6px;
}

QMenu::item {
    padding: 7px 20px 7px 12px;
    border-radius: 4px;
    color: #1C1E21;
}

QMenu::item:selected {
    background-color: #EEF3FB;
    color: #0A66C2;
}

QToolTip {
    background-color: #1C1E21;
    border: none;
    color: #FFFFFF;
    padding: 5px 10px;
    border-radius: 4px;
}

QDialog QWidget {
    background-color: #F3F2EF;
}

QMessageBox {
    background-color: #FFFFFF;
}

QMessageBox QLabel {
    color: #1C1E21;
}
"""
