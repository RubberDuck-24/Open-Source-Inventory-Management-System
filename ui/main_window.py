"""
main_window.py  –  Main application window
Layout:
  [ Sidebar: category tree ] | [ Centre: search bar + parts table ] | [ Right: detail panel ]
"""

import os, sys, subprocess
from pathlib import Path
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QTreeWidget, QTreeWidgetItem, QFrame, QScrollArea,
    QSizePolicy, QMessageBox, QAbstractItemView,
)
from PySide6.QtCore  import Qt, QTimer, QSize, QUrl
from PySide6.QtGui   import QPixmap, QIcon, QFont, QColor, QDesktopServices

import database as db
from ui.part_dialog      import PartDialog
from ui.category_dialog  import CategoryDialog
from ui.settings_dialog  import SettingsDialog, GitWorker
import git_sync
import settings as cfg


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Inventory Management")
        self.setMinimumSize(1200, 700)
        self.resize(1400, 800)

        self._current_category_id = None
        self._selected_part_id    = None
        self._search_timer        = QTimer()
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self._refresh_parts)

        self._sync_worker = None
        self._build_ui()
        self._load_categories()
        self._refresh_parts()
        self._update_statusbar()
        # Auto-sync on startup if configured
        QTimer.singleShot(800, self._auto_sync_on_startup)

    # ── UI Construction ───────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Top bar ───────────────────────────────────────────────────────
        topbar = QWidget(); topbar.setObjectName("topbar")
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(16, 10, 16, 10)
        tb.setSpacing(12)

        # App title / logo
        logo = QLabel("Inventory Management")
        logo.setStyleSheet(
            "font-size:15px; font-weight:800; color:#0A66C2;"
            "font-family: 'Segoe UI', sans-serif; letter-spacing:0px;"
        )
        tb.addWidget(logo)

        # Separator
        sep = QFrame(); sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("color:#E0DDD8;"); sep.setFixedHeight(24)
        tb.addWidget(sep)

        # Search
        search_wrap = QWidget()
        sw = QHBoxLayout(search_wrap)
        sw.setContentsMargins(0, 0, 0, 0); sw.setSpacing(0)

        search_icon = QLabel("🔍")
        search_icon.setStyleSheet("font-size:13px; padding-left:10px; position:absolute;")
        self.search_box = QLineEdit()
        self.search_box.setObjectName("search_box")
        self.search_box.setPlaceholderText("Search parts — name, value, manufacturer, location…")
        self.search_box.textChanged.connect(lambda: self._search_timer.start(300))
        sw.addWidget(search_icon)
        sw.addWidget(self.search_box)
        tb.addWidget(search_wrap, 1)

        tb.addStretch()

        # Action buttons
        btn_add = QPushButton("＋  Add Part")
        btn_add.clicked.connect(self._add_part)
        btn_add.setToolTip("Add a new component")

        btn_cats = QPushButton("⚙  Categories")
        btn_cats.setObjectName("btn_secondary")
        btn_cats.clicked.connect(self._manage_categories)

        self.btn_sync = QPushButton("↕  Sync")
        self.btn_sync.setObjectName("btn_secondary")
        self.btn_sync.setToolTip("Push & pull changes to/from GitHub")
        self.btn_sync.clicked.connect(self._sync)

        btn_settings = QPushButton("⚙")
        btn_settings.setObjectName("btn_secondary")
        btn_settings.setFixedWidth(36)
        btn_settings.setToolTip("Settings")
        btn_settings.clicked.connect(self._open_settings)

        tb.addWidget(self.btn_sync)
        tb.addWidget(btn_cats)
        tb.addWidget(btn_add)
        tb.addWidget(btn_settings)
        root.addWidget(topbar)

        # ── Body splitter ─────────────────────────────────────────────────
        body = QSplitter(Qt.Horizontal)
        body.setHandleWidth(1)

        # Left – sidebar
        body.addWidget(self._build_sidebar())

        # Centre – parts table
        body.addWidget(self._build_centre())

        # Right – detail panel
        body.addWidget(self._build_detail_panel())

        body.setSizes([220, 760, 320])
        body.setStretchFactor(1, 1)
        root.addWidget(body, 1)

        # Status bar
        self.statusBar().showMessage("Ready")

    # ── Sidebar ───────────────────────────────────────────────────────────

    def _build_sidebar(self):
        sb = QWidget(); sb.setObjectName("sidebar")
        lay = QVBoxLayout(sb)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        title = QLabel("CATEGORIES")
        title.setObjectName("sidebar_title")
        lay.addWidget(title)

        self.cat_tree = QTreeWidget()
        self.cat_tree.setHeaderHidden(True)
        self.cat_tree.setIndentation(16)
        self.cat_tree.itemClicked.connect(self._on_category_click)
        lay.addWidget(self.cat_tree, 1)

        # "All Parts" entry at bottom
        btn_all = QPushButton("  ☰  All Parts")
        btn_all.setObjectName("btn_secondary")
        btn_all.setStyleSheet(
            "text-align:left; padding:10px 14px; border-radius:0; border:none;"
            "border-top: 1px solid #E0DDD8; color:#0A66C2; font-weight:600;"
            "background:#FFFFFF;"
        )
        btn_all.clicked.connect(self._show_all_parts)
        lay.addWidget(btn_all)
        return sb

    # ── Centre ────────────────────────────────────────────────────────────

    def _build_centre(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Category breadcrumb bar
        self.breadcrumb = QLabel("All Parts")
        self.breadcrumb.setStyleSheet(
            "padding: 8px 16px; font-size:12px; color:#666666; "
            "border-bottom: 1px solid #E0DDD8; background:#FFFFFF;"
        )
        lay.addWidget(self.breadcrumb)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Value", "Package", "Manufacturer", "Location", "Qty", "Category"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.table.setShowGrid(False)
        self.table.setRowHeight(0, 38)
        self.table.itemSelectionChanged.connect(self._on_part_select)
        self.table.doubleClicked.connect(self._edit_part)

        lay.addWidget(self.table, 1)

        # Bottom action bar
        action_bar = QWidget(); action_bar.setObjectName("topbar")
        ab = QHBoxLayout(action_bar)
        ab.setContentsMargins(12, 8, 12, 8); ab.setSpacing(8)

        self.lbl_count = QLabel("0 parts")
        self.lbl_count.setStyleSheet("color:#888888; font-size:12px;")
        ab.addWidget(self.lbl_count)
        ab.addStretch()

        btn_edit = QPushButton("✏  Edit")
        btn_edit.setObjectName("btn_secondary")
        btn_edit.clicked.connect(self._edit_part)

        btn_del = QPushButton("🗑  Delete")
        btn_del.setObjectName("btn_danger")
        btn_del.clicked.connect(self._delete_part)

        ab.addWidget(btn_edit)
        ab.addWidget(btn_del)
        lay.addWidget(action_bar)

        return w

    # ── Detail panel ──────────────────────────────────────────────────────

    def _build_detail_panel(self):
        self.detail = QWidget(); self.detail.setObjectName("detail_panel")
        lay = QVBoxLayout(self.detail)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(0)

        # Image
        self.d_image = QLabel()
        self.d_image.setObjectName("image_frame")
        self.d_image.setFixedSize(268, 200)
        self.d_image.setAlignment(Qt.AlignCenter)
        self.d_image.setText("No image")
        self.d_image.setStyleSheet(
            "border: 1px solid #E0DDD8; border-radius:8px; color:#AAAAAA; font-size:11px;"
        )
        lay.addWidget(self.d_image, 0, Qt.AlignHCenter)
        lay.addSpacing(14)

        # Part name
        self.d_name = QLabel("—")
        self.d_name.setObjectName("part_name_label")
        self.d_name.setWordWrap(True)
        lay.addWidget(self.d_name)
        lay.addSpacing(4)

        # Scrollable fields
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        self.d_fields_lay = QVBoxLayout(inner)
        self.d_fields_lay.setContentsMargins(0, 4, 0, 4)
        self.d_fields_lay.setSpacing(2)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        # Open datasheet button
        self.btn_open_ds = QPushButton("📄  Open Datasheet")
        self.btn_open_ds.setObjectName("btn_secondary")
        self.btn_open_ds.clicked.connect(self._open_datasheet)
        self.btn_open_ds.setVisible(False)
        lay.addSpacing(8)
        lay.addWidget(self.btn_open_ds)

        return self.detail

    def _add_detail_field(self, label: str, value: str):
        if not value:
            return
        lbl = QLabel(label)
        lbl.setObjectName("field_label")
        val = QLabel(value)
        val.setObjectName("field_value")
        val.setWordWrap(True)
        self.d_fields_lay.addWidget(lbl)
        self.d_fields_lay.addWidget(val)
        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color:#EEEEEE; margin: 4px 0;")
        self.d_fields_lay.addWidget(sep)

    # ── Data loading ──────────────────────────────────────────────────────

    def _load_categories(self):
        self.cat_tree.clear()
        cats = db.get_all_categories()
        cat_map = {c["id"]: c for c in cats}
        items  = {}

        top = sorted([c for c in cats if c["parent_id"] is None], key=lambda x: x["name"])
        subs = [c for c in cats if c["parent_id"] is not None]

        for c in top:
            item = QTreeWidgetItem([c["name"]])
            item.setData(0, Qt.UserRole, c["id"])
            items[c["id"]] = item
            self.cat_tree.addTopLevelItem(item)

        for c in sorted(subs, key=lambda x: x["name"]):
            parent_item = items.get(c["parent_id"])
            if parent_item:
                item = QTreeWidgetItem([c["name"]])
                item.setData(0, Qt.UserRole, c["id"])
                items[c["id"]] = item
                parent_item.addChild(item)

        self.cat_tree.expandAll()

    def _refresh_parts(self):
        search = self.search_box.text()
        parts  = db.get_parts(self._current_category_id, search)
        self._fill_table(parts)
        self._update_statusbar()

    def _fill_table(self, parts):
        self.table.setRowCount(0)
        self._parts_data = parts
        for row, p in enumerate(parts):
            self.table.insertRow(row)
            self.table.setRowHeight(row, 38)

            items = [
                p["name"]         or "",
                p["value"]        or "",
                p["package"]      or "",
                p["manufacturer"] or "",
                p["location"]     or "",
                str(p["quantity"] or 0),
                p["category_name"] or "—",
            ]
            for col, text in enumerate(items):
                cell = QTableWidgetItem(text)
                cell.setData(Qt.UserRole, p["id"])
                if col == 5:  # qty
                    cell.setTextAlignment(Qt.AlignCenter)
                    qty = p["quantity"] or 0
                    if qty == 0:
                        cell.setForeground(QColor("#CC1016"))
                    elif qty < 5:
                        cell.setForeground(QColor("#B06A00"))
                self.table.setItem(row, col, cell)

        self.lbl_count.setText(f"{len(parts)} part{'s' if len(parts) != 1 else ''}")
        # Clear detail panel if nothing selected
        if len(parts) == 0:
            self._clear_detail()

    def _on_category_click(self, item, col):
        cat_id = item.data(0, Qt.UserRole)
        self._current_category_id = cat_id
        self.breadcrumb.setText(f"  {item.text(0)}")
        self._refresh_parts()

    def _show_all_parts(self):
        self._current_category_id = None
        self.breadcrumb.setText("  All Parts")
        self.cat_tree.clearSelection()
        self._refresh_parts()

    def _on_part_select(self):
        rows = self.table.selectedItems()
        if not rows:
            return
        part_id = rows[0].data(Qt.UserRole)
        self._selected_part_id = part_id
        self._show_detail(part_id)

    def _show_detail(self, part_id: int):
        part = db.get_part(part_id)
        if not part:
            return

        # Image
        if part["image_path"] and Path(part["image_path"]).exists():
            pix = QPixmap(part["image_path"])
            pix = pix.scaled(264, 196, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.d_image.setPixmap(pix)
            self.d_image.setText("")
        else:
            self.d_image.setPixmap(QPixmap())
            self.d_image.setText("No image")

        self.d_name.setText(part["name"])

        # Clear old fields
        while self.d_fields_lay.count():
            item = self.d_fields_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._add_detail_field("PART NUMBER",   part["part_number"])
        self._add_detail_field("VALUE",         part["value"])
        self._add_detail_field("PACKAGE",       part["package"])
        self._add_detail_field("MANUFACTURER",  part["manufacturer"])
        self._add_detail_field("LOCATION",      part["location"])
        self._add_detail_field("QUANTITY",      str(part["quantity"]) if part["quantity"] is not None else "")
        self._add_detail_field("CATEGORY",      part["category_name"])
        self._add_detail_field("DESCRIPTION",   part["description"])
        self._add_detail_field("NOTES",         part["notes"])

        # Attachments
        atts = db.get_attachments(part_id)
        self._current_attachments = atts
        if atts:
            att_lbl = QLabel("ATTACHMENTS")
            att_lbl.setObjectName("field_label")
            self.d_fields_lay.addWidget(att_lbl)
            for a in atts:
                al = QLabel(f"📄 {a['label']}")
                al.setObjectName("field_value")
                al.setStyleSheet("color:#0A66C2; text-decoration:underline; cursor:pointer;")
                al.mousePressEvent = lambda e, path=a["file_path"]: self._open_file(path)
                self.d_fields_lay.addWidget(al)

        self.d_fields_lay.addStretch()
        self.btn_open_ds.setVisible(bool(atts))

    def _clear_detail(self):
        self.d_image.setPixmap(QPixmap())
        self.d_image.setText("No image")
        self.d_name.setText("—")
        while self.d_fields_lay.count():
            item = self.d_fields_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.btn_open_ds.setVisible(False)

    # ── Part actions ──────────────────────────────────────────────────────

    def _add_part(self):
        dlg = PartDialog(self)
        if dlg.exec():
            self._load_categories()
            self._refresh_parts()
            self._update_statusbar()

    def _edit_part(self):
        if self._selected_part_id is None:
            return
        dlg = PartDialog(self, part_id=self._selected_part_id)
        if dlg.exec():
            self._load_categories()
            self._refresh_parts()
            self._show_detail(self._selected_part_id)

    def _delete_part(self):
        if self._selected_part_id is None:
            return
        part = db.get_part(self._selected_part_id)
        reply = QMessageBox.question(
            self, "Delete Part",
            f"Delete '{part['name']}'? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            db.delete_part(self._selected_part_id)
            self._selected_part_id = None
            self._clear_detail()
            self._refresh_parts()
            self._update_statusbar()

    def _manage_categories(self):
        dlg = CategoryDialog(self)
        dlg.exec()
        self._load_categories()
        self._refresh_parts()

    # ── File / datasheet ──────────────────────────────────────────────────

    def _open_file(self, path: str):
        if not path:
            return
        if path.startswith("http://") or path.startswith("https://"):
            QDesktopServices.openUrl(QUrl(path))
            return
        if not Path(path).exists():
            QMessageBox.warning(self, "File not found", f"Cannot find:\n{path}")
            return
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.run(["open", path])
        else:
            subprocess.run(["xdg-open", path])

    def _open_datasheet(self):
        if hasattr(self, "_current_attachments") and self._current_attachments:
            self._open_file(self._current_attachments[0]["file_path"])

    # ── Status bar ────────────────────────────────────────────────────────

    def _update_statusbar(self):
        s = db.get_stats()
        self.statusBar().showMessage(
            f"  {s['parts']} parts  ·  {s['quantity']} total components  "
            f"·  {s['categories']} categories  ·  {s['attachments']} attachments"
        )

    # ── Settings & Sync ───────────────────────────────────────────────────

    def _open_settings(self):
        dlg = SettingsDialog(self)
        dlg.exec()
        # Update sync button state
        is_git = cfg.get("storage_mode") == "git"
        repo = cfg.get("repo_path")
        self.btn_sync.setEnabled(is_git and bool(repo))
        if not is_git:
            self.btn_sync.setToolTip("Switch to Git-synced storage in Settings to enable sync")
        else:
            self.btn_sync.setToolTip(
                f"Sync with: {repo}" if repo else "Set a repo path in Settings first"
            )

    def _auto_sync_on_startup(self):
        if cfg.get("storage_mode") != "git":
            return
        if not cfg.get("auto_sync"):
            return
        repo = cfg.get("repo_path")
        if not repo:
            return
        self.statusBar().showMessage("  Auto-syncing on startup…")
        self._run_sync(git_sync.pull_only, repo)

    def _sync(self):
        if cfg.get("storage_mode") != "git":
            QMessageBox.information(
                self, "Local Storage Mode",
                "Sync is only available in Git-synced storage mode. "
                "Switch modes in Settings first."
            )
            return
        repo = cfg.get("repo_path")
        if not repo:
            QMessageBox.information(
                self, "No Repo Configured",
                "Please go to Settings (⚙ button, top right) and set your "
                "local Git repo folder first."
            )
            return
        val = git_sync.validate_repo(repo)
        if not val.success:
            QMessageBox.warning(self, "Repo Problem", val.message + "\n\n" + val.detail)
            return
        self.btn_sync.setText("Syncing…")
        self.btn_sync.setEnabled(False)
        self._run_sync(git_sync.sync, repo)

    def _run_sync(self, fn, *args):
        self._sync_worker = GitWorker(fn, *args)
        self._sync_worker.done.connect(self._on_sync_done)
        self._sync_worker.start()

    def _on_sync_done(self, result):
        self.btn_sync.setText("↕  Sync")
        self.btn_sync.setEnabled(True)
        if result.success:
            self.statusBar().showMessage(f"  {result.message}  ·  {result.detail}")
            self._refresh_parts()
        else:
            self.statusBar().showMessage(f"  ✗ Sync failed: {result.message}")
            QMessageBox.warning(
                self, "Sync Failed",
                f"{result.message}\n\n{result.detail}"
            )
