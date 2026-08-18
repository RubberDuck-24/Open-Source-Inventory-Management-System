"""
settings_dialog.py  –  Settings: Git repo path, auto-sync, connection test
"""

import sys
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QWidget, QLabel,
    QPushButton, QLineEdit, QCheckBox, QFileDialog,
    QFrame, QTextEdit, QSizePolicy,
)
from PySide6.QtCore import Qt, QThread, Signal

import settings as cfg
import git_sync


# ── Background worker for git operations ──────────────────────────────────────

class GitWorker(QThread):
    done = Signal(object)   # emits SyncResult

    def __init__(self, fn, *args):
        super().__init__()
        self._fn   = fn
        self._args = args

    def run(self):
        result = self._fn(*self._args)
        self.done.emit(result)


# ── Settings Dialog ───────────────────────────────────────────────────────────

class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(560, 480)
        self.setModal(True)
        self._worker = None
        self._build_ui()
        self._load_settings()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ────────────────────────────────────────────────────────
        hdr = QWidget(); hdr.setObjectName("topbar")
        hl = QHBoxLayout(hdr); hl.setContentsMargins(24, 16, 24, 16)
        t = QLabel("Settings")
        t.setStyleSheet("font-size:16px; font-weight:700; color:#0A66C2;")
        hl.addWidget(t)
        root.addWidget(hdr)

        # ── Body ──────────────────────────────────────────────────────────
        body = QWidget()
        body.setStyleSheet("background:#FFFFFF;")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(28, 24, 28, 12)
        bl.setSpacing(20)

        # ── Section: Git Sync ─────────────────────────────────────────────
        section_lbl = QLabel("Git Sync")
        section_lbl.setStyleSheet(
            "font-size:13px; font-weight:700; color:#1C1E21; "
            "border-bottom: 2px solid #E0DDD8; padding-bottom:6px;"
        )
        bl.addWidget(section_lbl)

        info = QLabel(
            "Sync your inventory across computers using a private GitHub repository.\n"
            "Clone the repo on each machine, then point the app to that folder."
        )
        info.setStyleSheet("color:#666666; font-size:12px; line-height:1.5;")
        info.setWordWrap(True)
        bl.addWidget(info)

        # Repo path row
        path_lbl = QLabel("LOCAL REPO FOLDER")
        path_lbl.setStyleSheet("font-size:10px; font-weight:700; letter-spacing:1px; color:#888888;")
        bl.addWidget(path_lbl)

        path_row = QHBoxLayout(); path_row.setSpacing(8)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("e.g. C:\\Projects\\my-inventory-repo")
        path_row.addWidget(self.path_edit)

        btn_browse = QPushButton("Browse…")
        btn_browse.setObjectName("btn_secondary")
        btn_browse.setMinimumWidth(110)
        btn_browse.clicked.connect(self._browse)
        path_row.addWidget(btn_browse)
        bl.addLayout(path_row)

        # Test button + status on same row
        test_row = QHBoxLayout(); test_row.setSpacing(8)
        self.btn_test = QPushButton("Test Connection")
        self.btn_test.setObjectName("btn_secondary")
        self.btn_test.setFixedWidth(150)
        self.btn_test.clicked.connect(self._test_connection)
        test_row.addWidget(self.btn_test)
        test_row.addStretch()
        bl.addLayout(test_row)

        # Status output box
        self.status_box = QTextEdit()
        self.status_box.setReadOnly(True)
        self.status_box.setFixedHeight(90)
        self.status_box.setStyleSheet(
            "background:#F8F9FA; border:1px solid #E0DDD8; border-radius:4px; "
            "font-family: 'Consolas','Courier New', monospace; font-size:12px; color:#333333;"
        )
        self.status_box.setPlaceholderText("Connection status will appear here…")
        bl.addWidget(self.status_box)

        # ── Auto-sync ─────────────────────────────────────────────────────
        self.auto_sync_cb = QCheckBox("  Pull latest changes automatically on startup")
        self.auto_sync_cb.setStyleSheet("color:#333333; font-size:13px;")
        bl.addWidget(self.auto_sync_cb)

        bl.addStretch()

        root.addWidget(body, 1)

        # ── Footer ────────────────────────────────────────────────────────
        ftr = QWidget(); ftr.setObjectName("topbar")
        fl = QHBoxLayout(ftr); fl.setContentsMargins(24, 12, 24, 12); fl.setSpacing(10)
        fl.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setObjectName("btn_secondary")
        btn_cancel.clicked.connect(self.reject)

        self.btn_save = QPushButton("Save Settings")
        self.btn_save.clicked.connect(self._save)

        fl.addWidget(btn_cancel)
        fl.addWidget(self.btn_save)
        root.addWidget(ftr)

    # ── Logic ──────────────────────────────────────────────────────────────

    def _load_settings(self):
        s = cfg.load()
        self.path_edit.setText(s.get("repo_path", ""))
        self.auto_sync_cb.setChecked(s.get("auto_sync", False))

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select your cloned Git repo folder",
            self.path_edit.text() or ""
        )
        if folder:
            self.path_edit.setText(folder)

    def _set_status(self, text: str, ok: bool = True):
        colour = "#1a7f37" if ok else "#cc0000"
        self.status_box.setStyleSheet(
            f"background:#F8F9FA; border:1px solid #E0DDD8; border-radius:4px; "
            f"font-family:'Consolas','Courier New',monospace; font-size:12px; color:{colour};"
        )
        self.status_box.setPlainText(text)

    def _test_connection(self):
        path = self.path_edit.text().strip()
        if not path:
            self._set_status("Please enter a repo folder path first.", ok=False)
            return

        self.btn_test.setText("Testing…")
        self.btn_test.setEnabled(False)
        self._set_status("Checking…")

        self._worker = GitWorker(git_sync.validate_repo, path)
        self._worker.done.connect(self._on_test_done)
        self._worker.start()

    def _on_test_done(self, result):
        self.btn_test.setText("Test Connection")
        self.btn_test.setEnabled(True)
        msg = result.message
        if result.detail:
            msg += f"\n\n{result.detail}"
        if result.success:
            last = git_sync.get_last_commit(self.path_edit.text().strip())
            remote = git_sync.get_remote_url(self.path_edit.text().strip())
            msg += f"\n\nRemote:  {remote}\nLast commit:  {last}"
        self._set_status(msg, ok=result.success)

    def _save(self):
        s = cfg.load()
        s["repo_path"]  = self.path_edit.text().strip()
        s["auto_sync"]  = self.auto_sync_cb.isChecked()
        cfg.save(s)
        self.accept()
