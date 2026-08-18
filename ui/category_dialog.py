"""
category_dialog.py  –  Manage categories (add / rename / delete)
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QPushButton, QInputDialog, QMessageBox, QLabel, QWidget,
)
from PySide6.QtCore import Qt
import database as db


class CategoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("cat_dialog")
        self.setWindowTitle("Manage Categories")
        self.setMinimumSize(420, 500)
        self.setModal(True)
        self._build_ui()
        self._load()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Header
        hdr = QWidget(); hdr.setObjectName("topbar")
        hl = QHBoxLayout(hdr); hl.setContentsMargins(20, 14, 20, 14)
        t = QLabel("Manage Categories")
        t.setStyleSheet("font-size:15px; font-weight:700; color:#0A66C2;")
        hl.addWidget(t)
        lay.addWidget(hdr)

        # Tree
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(20)
        lay.addWidget(self.tree, 1)

        # Buttons
        btn_bar = QWidget(); btn_bar.setObjectName("topbar")
        bl = QHBoxLayout(btn_bar); bl.setContentsMargins(16, 10, 16, 10); bl.setSpacing(8)

        self.btn_add_top  = QPushButton("+ Top Level")
        self.btn_add_sub  = QPushButton("+ Sub-Category")
        self.btn_rename   = QPushButton("Rename")
        self.btn_delete   = QPushButton("Delete")
        self.btn_close    = QPushButton("Done")

        self.btn_add_sub.setObjectName("btn_secondary")
        self.btn_rename.setObjectName("btn_secondary")
        self.btn_delete.setObjectName("btn_danger")

        self.btn_add_top.clicked.connect(self._add_top)
        self.btn_add_sub.clicked.connect(self._add_sub)
        self.btn_rename.clicked.connect(self._rename)
        self.btn_delete.clicked.connect(self._delete)
        self.btn_close.clicked.connect(self.accept)

        for b in [self.btn_add_top, self.btn_add_sub, self.btn_rename, self.btn_delete]:
            bl.addWidget(b)
        bl.addStretch()
        bl.addWidget(self.btn_close)
        lay.addWidget(btn_bar)

    def _load(self):
        self.tree.clear()
        cats = db.get_all_categories()
        cat_map = {c["id"]: c for c in cats}
        items = {}

        top = [c for c in cats if c["parent_id"] is None]
        for c in sorted(top, key=lambda x: x["name"]):
            item = QTreeWidgetItem([c["name"]])
            item.setData(0, Qt.UserRole, c["id"])
            items[c["id"]] = item
            self.tree.addTopLevelItem(item)

        subs = [c for c in cats if c["parent_id"] is not None]
        for c in sorted(subs, key=lambda x: x["name"]):
            parent_item = items.get(c["parent_id"])
            if parent_item:
                item = QTreeWidgetItem([c["name"]])
                item.setData(0, Qt.UserRole, c["id"])
                items[c["id"]] = item
                parent_item.addChild(item)

        self.tree.expandAll()

    def _selected_id(self):
        item = self.tree.currentItem()
        return item.data(0, Qt.UserRole) if item else None

    def _add_top(self):
        name, ok = QInputDialog.getText(self, "New Category", "Category name:")
        if ok and name.strip():
            db.add_category(name.strip())
            self._load()

    def _add_sub(self):
        parent_id = self._selected_id()
        if parent_id is None:
            QMessageBox.information(self, "Select Parent", "Please select a parent category first.")
            return
        name, ok = QInputDialog.getText(self, "New Sub-Category", "Sub-category name:")
        if ok and name.strip():
            db.add_category(name.strip(), parent_id)
            self._load()

    def _rename(self):
        cat_id = self._selected_id()
        if cat_id is None:
            return
        item = self.tree.currentItem()
        name, ok = QInputDialog.getText(self, "Rename", "New name:", text=item.text(0))
        if ok and name.strip():
            db.rename_category(cat_id, name.strip())
            self._load()

    def _delete(self):
        cat_id = self._selected_id()
        if cat_id is None:
            return
        item = self.tree.currentItem()
        reply = QMessageBox.question(
            self, "Delete Category",
            f"Delete '{item.text(0)}' and all its sub-categories?\n"
            "Parts in this category will become uncategorised.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            db.delete_category(cat_id)
            self._load()
