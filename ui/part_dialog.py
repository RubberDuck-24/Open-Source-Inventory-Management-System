"""
part_dialog.py  –  Add / Edit a part
"""

import shutil, os
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QTextEdit, QSpinBox, QComboBox,
    QPushButton, QFileDialog, QFrame, QScrollArea, QWidget,
    QListWidget, QListWidgetItem, QMessageBox, QSizePolicy,
)
from PySide6.QtCore  import Qt, QSize, QThread, Signal
from PySide6.QtGui   import QPixmap, QIcon

import sys
import database as db
import digikey_api

IMAGES_DIR = Path(__file__).parent.parent / "images"
IMAGES_DIR.mkdir(exist_ok=True)


def _display_name(file_path: str) -> str:
    """Short display name for an attachment - a local filename, or the
    path portion of a URL (e.g. a DigiKey datasheet link)."""
    if file_path.startswith("http://") or file_path.startswith("https://"):
        from urllib.parse import urlparse, unquote
        name = Path(urlparse(file_path).path).name
        return unquote(name) or file_path
    return Path(file_path).name


# Keyword -> substring to look for among the user's existing category names.
# Only matches an existing category; never creates a new one.
_CATEGORY_KEYWORDS = [
    ("microcontroller",          "microcontroller"),
    ("operational amplifier",    "op-amp"),
    ("op amp",                   "op-amp"),
    ("op-amp",                   "op-amp"),
    ("transistor",                "transistor"),
    ("resistor",                  "resistor"),
    ("capacitor",                 "capacitor"),
    ("inductor",                  "inductor"),
    ("coil",                      "inductor"),
    ("choke",                     "inductor"),
    ("logic",                     "logic"),
    ("connector",                 "header"),
    ("header",                    "header"),
    ("jst",                       "jst"),
]


def _guess_category_id(categories, dk_text: str):
    """Best-effort match of DigiKey's category/family text against the
    user's existing category names. Returns a category id, or None."""
    dk_text = (dk_text or "").lower()
    if not dk_text:
        return None
    for keyword, target in _CATEGORY_KEYWORDS:
        if keyword in dk_text:
            for c in categories:
                if target in c["name"].lower():
                    return c["id"]
    return None


class DigiKeyLookupWorker(QThread):
    done   = Signal(dict)
    failed = Signal(str)

    def __init__(self, part_number: str):
        super().__init__()
        self._part_number = part_number

    def run(self):
        try:
            result = digikey_api.lookup_part(self._part_number)
        except digikey_api.DigiKeyError as e:
            self.failed.emit(str(e))
            return
        except Exception as e:
            self.failed.emit(f"Unexpected error: {e}")
            return

        photo_url = result.get("photo_url")
        if photo_url:
            try:
                ext = Path(photo_url.split("?")[0]).suffix or ".jpg"
                safe_name = "".join(c for c in self._part_number if c.isalnum() or c in "-_") or "digikey_part"
                dest = IMAGES_DIR / f"{safe_name}{ext}"
                dest.write_bytes(digikey_api.fetch_photo_bytes(photo_url))
                result["local_photo_path"] = str(dest)
            except Exception:
                result["local_photo_path"] = ""

        self.done.emit(result)


class PartDialog(QDialog):
    def __init__(self, parent=None, part_id: int | None = None):
        super().__init__(parent)
        self.part_id    = part_id
        self.image_path = ""
        self._new_attachments: list[tuple[str,str]] = []   # (label, src_path)
        self._del_attachments: list[int] = []               # attachment ids to delete
        self._dk_worker = None

        self.setWindowTitle("Edit Part" if part_id else "Add New Part")
        self.setMinimumSize(640, 680)
        self.setModal(True)

        self._build_ui()
        self._populate_categories()

        if part_id:
            self._load_part(part_id)

    # ── UI Construction ───────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Title bar
        title_bar = QWidget()
        title_bar.setObjectName("topbar")
        tb_lay = QHBoxLayout(title_bar)
        tb_lay.setContentsMargins(20, 12, 20, 12)
        title_lbl = QLabel("Edit Part" if self.part_id else "Add New Part")
        title_lbl.setStyleSheet("font-size:15px; font-weight:700; color:#0A66C2;")
        tb_lay.addWidget(title_lbl)
        tb_lay.addStretch()
        root.addWidget(title_bar)

        # Scrollable form area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        scroll.setWidget(inner)
        form_root = QVBoxLayout(inner)
        form_root.setContentsMargins(24, 20, 24, 20)
        form_root.setSpacing(20)

        # ── Two-column layout ─────────────────────────────────────────────
        two_col = QHBoxLayout()
        two_col.setSpacing(24)

        # Left – main form fields
        left = QFormLayout()
        left.setSpacing(10)
        left.setLabelAlignment(Qt.AlignRight)

        def lbl(text):
            l = QLabel(text)
            l.setStyleSheet("font-size:11px; font-weight:700; letter-spacing:1px; color:#888888;")
            return l

        self.f_name    = QLineEdit(); self.f_name.setPlaceholderText("e.g. 10kΩ Resistor")
        self.f_pn      = QLineEdit(); self.f_pn.setPlaceholderText("e.g. RC0402FR-0710KL")
        self.f_value   = QLineEdit(); self.f_value.setPlaceholderText("e.g. 10kΩ, 100nF, 3.3V")
        self.f_package = QLineEdit(); self.f_package.setPlaceholderText("e.g. 0402, SOT-23, DIP-8")
        self.f_mfr     = QLineEdit(); self.f_mfr.setPlaceholderText("e.g. Yageo, Texas Instruments")
        self.f_loc     = QLineEdit(); self.f_loc.setPlaceholderText("e.g. Drawer A1, Shelf B3")
        self.f_qty     = QSpinBox();  self.f_qty.setRange(0, 999999); self.f_qty.setValue(0)
        self.f_cat     = QComboBox()

        left.addRow(lbl("NAME *"),        self.f_name)

        pn_row = QHBoxLayout(); pn_row.setSpacing(6)
        pn_row.addWidget(self.f_pn)
        self.btn_dk_lookup = QPushButton("🔎 DigiKey")
        self.btn_dk_lookup.setObjectName("btn_secondary")
        self.btn_dk_lookup.setToolTip("Look up this part number on DigiKey and auto-fill details + datasheet")
        self.btn_dk_lookup.clicked.connect(self._lookup_digikey)
        pn_row.addWidget(self.btn_dk_lookup)
        left.addRow(lbl("PART NUMBER"), pn_row)

        left.addRow(lbl("VALUE"),         self.f_value)
        left.addRow(lbl("PACKAGE"),       self.f_package)
        left.addRow(lbl("MANUFACTURER"),  self.f_mfr)
        left.addRow(lbl("LOCATION"),      self.f_loc)
        left.addRow(lbl("QUANTITY"),      self.f_qty)
        left.addRow(lbl("CATEGORY"),      self.f_cat)

        # Right – image
        right = QVBoxLayout()
        right.setSpacing(8)
        img_lbl = QLabel("PHOTO")
        img_lbl.setStyleSheet("font-size:11px; font-weight:700; letter-spacing:1px; color:#4A7A4A;")
        right.addWidget(img_lbl)

        self.img_preview = QLabel()
        self.img_preview.setObjectName("image_frame")
        self.img_preview.setFixedSize(160, 160)
        self.img_preview.setAlignment(Qt.AlignCenter)
        self.img_preview.setText("No image")
        self.img_preview.setStyleSheet(
            "border: 2px dashed #CCCCCC; border-radius:8px; color:#AAAAAA; font-size:11px;"
        )
        right.addWidget(self.img_preview)

        btn_img = QPushButton("Choose Image…")
        btn_img.setObjectName("btn_secondary")
        btn_img.clicked.connect(self._pick_image)
        right.addWidget(btn_img)

        btn_clear_img = QPushButton("Clear Image")
        btn_clear_img.setObjectName("btn_secondary")
        btn_clear_img.clicked.connect(self._clear_image)
        right.addWidget(btn_clear_img)
        right.addStretch()

        two_col.addLayout(left, 3)
        two_col.addLayout(right, 1)
        form_root.addLayout(two_col)

        # ── Description ───────────────────────────────────────────────────
        desc_lbl = QLabel("DESCRIPTION")
        desc_lbl.setStyleSheet("font-size:11px; font-weight:700; letter-spacing:1px; color:#888888;")
        form_root.addWidget(desc_lbl)
        self.f_desc = QTextEdit()
        self.f_desc.setPlaceholderText("Short description of the component…")
        self.f_desc.setFixedHeight(70)
        form_root.addWidget(self.f_desc)

        # ── Notes ─────────────────────────────────────────────────────────
        notes_lbl = QLabel("NOTES")
        notes_lbl.setStyleSheet("font-size:11px; font-weight:700; letter-spacing:1px; color:#888888;")
        form_root.addWidget(notes_lbl)
        self.f_notes = QTextEdit()
        self.f_notes.setPlaceholderText("Additional notes, warnings, substitutions…")
        self.f_notes.setFixedHeight(70)
        form_root.addWidget(self.f_notes)

        # ── Attachments ───────────────────────────────────────────────────
        att_hdr = QHBoxLayout()
        att_lbl = QLabel("DATASHEETS / ATTACHMENTS")
        att_lbl.setStyleSheet("font-size:11px; font-weight:700; letter-spacing:1px; color:#888888;")
        att_hdr.addWidget(att_lbl)
        att_hdr.addStretch()
        btn_add_att = QPushButton("+ Add File")
        btn_add_att.setObjectName("btn_secondary")
        btn_add_att.clicked.connect(self._add_attachment)
        att_hdr.addWidget(btn_add_att)
        form_root.addLayout(att_hdr)

        self.att_list = QListWidget()
        self.att_list.setFixedHeight(90)
        self.att_list.setStyleSheet("QListWidget { border: 1px solid #2C3A2C; border-radius:4px; }")
        form_root.addWidget(self.att_list)

        btn_del_att = QPushButton("Remove Selected Attachment")
        btn_del_att.setObjectName("btn_secondary")
        btn_del_att.clicked.connect(self._remove_attachment)
        form_root.addWidget(btn_del_att)

        form_root.addStretch()
        root.addWidget(scroll)

        # ── Bottom buttons ────────────────────────────────────────────────
        btn_bar = QWidget()
        btn_bar.setObjectName("topbar")
        btn_lay = QHBoxLayout(btn_bar)
        btn_lay.setContentsMargins(20, 12, 20, 12)

        self.btn_save   = QPushButton("Save Part")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("btn_secondary")
        self.btn_save.clicked.connect(self._save)
        self.btn_cancel.clicked.connect(self.reject)

        btn_lay.addStretch()
        btn_lay.addWidget(self.btn_cancel)
        btn_lay.addWidget(self.btn_save)
        root.addWidget(btn_bar)

    def _populate_categories(self):
        """Build a flat list with indentation for sub-cats."""
        self.f_cat.addItem("— None —", None)
        cats = db.get_all_categories()
        # index by id
        cat_map = {c["id"]: c for c in cats}

        def depth(c):
            d, cur = 0, c
            while cur["parent_id"] is not None:
                cur = cat_map[cur["parent_id"]]
                d += 1
            return d

        # top-level first, then children
        top = [c for c in cats if c["parent_id"] is None]
        subs = [c for c in cats if c["parent_id"] is not None]

        for t in sorted(top, key=lambda x: x["name"]):
            self.f_cat.addItem(t["name"], t["id"])
            for s in sorted([c for c in subs if c["parent_id"] == t["id"]], key=lambda x: x["name"]):
                self.f_cat.addItem(f"  └ {s['name']}", s["id"])
                for ss in sorted([c for c in subs if c["parent_id"] == s["id"]], key=lambda x: x["name"]):
                    self.f_cat.addItem(f"    └ {ss['name']}", ss["id"])

    # ── Data loading ──────────────────────────────────────────────────────

    def _load_part(self, part_id: int):
        part = db.get_part(part_id)
        if not part:
            return
        self.f_name.setText(part["name"] or "")
        self.f_pn.setText(part["part_number"] or "")
        self.f_value.setText(part["value"] or "")
        self.f_package.setText(part["package"] or "")
        self.f_mfr.setText(part["manufacturer"] or "")
        self.f_loc.setText(part["location"] or "")
        self.f_qty.setValue(part["quantity"] or 0)
        self.f_desc.setPlainText(part["description"] or "")
        self.f_notes.setPlainText(part["notes"] or "")

        # Set category
        cat_id = part["category_id"]
        for i in range(self.f_cat.count()):
            if self.f_cat.itemData(i) == cat_id:
                self.f_cat.setCurrentIndex(i)
                break

        # Image
        if part["image_path"] and Path(part["image_path"]).exists():
            self.image_path = part["image_path"]
            self._show_image(part["image_path"])

        # Attachments
        for att in db.get_attachments(part_id):
            self._add_att_row(att["id"], att["label"], att["file_path"])

    # ── Image handling ────────────────────────────────────────────────────

    def _pick_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Image", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)"
        )
        if path:
            dest = IMAGES_DIR / Path(path).name
            if not dest.exists():
                shutil.copy2(path, dest)
            self.image_path = str(dest)
            self._show_image(str(dest))

    def _clear_image(self):
        self.image_path = ""
        self.img_preview.setPixmap(QPixmap())
        self.img_preview.setText("No image")

    def _show_image(self, path: str):
        pix = QPixmap(path)
        if not pix.isNull():
            pix = pix.scaled(156, 156, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.img_preview.setPixmap(pix)
            self.img_preview.setText("")
        else:
            self.img_preview.setText("Invalid image")

    # ── Attachments ───────────────────────────────────────────────────────

    def _add_att_row(self, att_id, label: str, file_path: str):
        item = QListWidgetItem(f"📄  {label}  —  {_display_name(file_path)}")
        item.setData(Qt.UserRole, (att_id, label, file_path))
        self.att_list.addItem(item)

    def _add_attachment(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Attachment", "", "Files (*.pdf *.doc *.docx *.txt *.zip *.png *.jpg *)"
        )
        if path:
            fname = Path(path).name
            label = fname.rsplit(".", 1)[0]   # default label = filename without ext
            self._new_attachments.append((label, path))
            item = QListWidgetItem(f"📄  {label}  —  {fname}  [new]")
            item.setData(Qt.UserRole, (None, label, path))
            self.att_list.addItem(item)

    # ── DigiKey lookup ────────────────────────────────────────────────────

    def _lookup_digikey(self):
        part_number = self.f_pn.text().strip()
        if not part_number:
            QMessageBox.information(
                self, "Part Number Needed",
                "Enter a DigiKey or manufacturer part number first."
            )
            return

        self.btn_dk_lookup.setText("Looking up…")
        self.btn_dk_lookup.setEnabled(False)

        self._dk_worker = DigiKeyLookupWorker(part_number)
        self._dk_worker.done.connect(self._on_dk_lookup_done)
        self._dk_worker.failed.connect(self._on_dk_lookup_failed)
        self._dk_worker.start()

    def _on_dk_lookup_done(self, result: dict):
        self.btn_dk_lookup.setText("🔎 DigiKey")
        self.btn_dk_lookup.setEnabled(True)

        name_source = result.get("part_number") or result.get("detailed_description") or result.get("description")
        if name_source and not self.f_name.text().strip():
            self.f_name.setText(name_source)
        if result.get("manufacturer"):
            self.f_mfr.setText(result["manufacturer"])
        if result.get("description") and not self.f_desc.toPlainText().strip():
            self.f_desc.setPlainText(result["description"])
        if result.get("package"):
            self.f_package.setText(result["package"])
        if result.get("value") and not self.f_value.text().strip():
            self.f_value.setText(result["value"])

        local_photo = result.get("local_photo_path")
        if local_photo:
            self.image_path = local_photo
            self._show_image(local_photo)

        if self.f_cat.currentData() is None:
            combined = f"{result.get('category_name', '')} {result.get('family_name', '')}"
            cat_id = _guess_category_id(db.get_all_categories(), combined)
            if cat_id is not None:
                for i in range(self.f_cat.count()):
                    if self.f_cat.itemData(i) == cat_id:
                        self.f_cat.setCurrentIndex(i)
                        break

        datasheet_url = result.get("datasheet_url")
        if datasheet_url:
            self._new_attachments.append(("Datasheet (DigiKey)", datasheet_url))
            self._add_att_row(None, "Datasheet (DigiKey)", datasheet_url)

        msg = "Part details filled in from DigiKey."
        if not datasheet_url:
            msg += "\n(No datasheet link was found for this part.)"
        QMessageBox.information(self, "DigiKey Lookup", msg)

    def _on_dk_lookup_failed(self, error: str):
        self.btn_dk_lookup.setText("🔎 DigiKey")
        self.btn_dk_lookup.setEnabled(True)
        QMessageBox.warning(self, "DigiKey Lookup Failed", error)

    def _remove_attachment(self):
        row = self.att_list.currentRow()
        if row < 0:
            return
        item = self.att_list.takeItem(row)
        data = item.data(Qt.UserRole)
        att_id = data[0] if data else None
        if att_id is not None:
            self._del_attachments.append(att_id)

    # ── Save ──────────────────────────────────────────────────────────────

    def _save(self):
        name = self.f_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation", "Part name is required.")
            return

        data = {
            "name":         name,
            "part_number":  self.f_pn.text().strip(),
            "value":        self.f_value.text().strip(),
            "package":      self.f_package.text().strip(),
            "manufacturer": self.f_mfr.text().strip(),
            "location":     self.f_loc.text().strip(),
            "quantity":     self.f_qty.value(),
            "description":  self.f_desc.toPlainText().strip(),
            "notes":        self.f_notes.toPlainText().strip(),
            "image_path":   self.image_path,
            "category_id":  self.f_cat.currentData(),
        }

        if self.part_id:
            db.update_part(self.part_id, data)
            pid = self.part_id
        else:
            pid = db.add_part(data)

        # Handle attachments
        for att_id in self._del_attachments:
            db.delete_attachment(att_id)

        for label, src_path in self._new_attachments:
            db.add_attachment(pid, label, src_path)

        self.saved_part_id = pid
        self.accept()
