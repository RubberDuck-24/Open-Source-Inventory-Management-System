"""
settings_dialog.py  –  Settings: Git repo path, auto-sync, connection test
"""

import sys
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QWidget, QLabel,
    QPushButton, QLineEdit, QCheckBox, QFileDialog,
    QFrame, QTextEdit, QSizePolicy, QScrollArea,
    QRadioButton, QButtonGroup,
)
from PySide6.QtCore import Qt, QThread, Signal

import settings as cfg
import git_sync
import digikey_api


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
        self.setMinimumSize(560, 620)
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

        # ── Section: Storage Location ───────────────────────────────────────
        storage_section_lbl = QLabel("Storage Location")
        storage_section_lbl.setStyleSheet(
            "font-size:13px; font-weight:700; color:#1C1E21; "
            "border-bottom: 2px solid #E0DDD8; padding-bottom:6px;"
        )
        bl.addWidget(storage_section_lbl)

        self.rb_storage_local = QRadioButton("  Local folder (no sync)")
        self.rb_storage_git   = QRadioButton("  Git-synced folder (sync across computers)")
        for rb in (self.rb_storage_local, self.rb_storage_git):
            rb.setStyleSheet("color:#333333; font-size:13px;")
        self._storage_group = QButtonGroup(self)
        self._storage_group.addButton(self.rb_storage_local)
        self._storage_group.addButton(self.rb_storage_git)
        self.rb_storage_local.toggled.connect(self._on_storage_mode_changed)
        bl.addWidget(self.rb_storage_local)
        bl.addWidget(self.rb_storage_git)

        # Local folder sub-section
        self.local_section = QWidget()
        local_lay = QVBoxLayout(self.local_section)
        local_lay.setContentsMargins(20, 8, 0, 0)
        local_lay.setSpacing(6)
        local_info = QLabel(
            "Stores your inventory as a plain file on this computer. Leave blank to use "
            "the app's own folder."
        )
        local_info.setStyleSheet("color:#666666; font-size:12px;")
        local_info.setWordWrap(True)
        local_lay.addWidget(local_info)
        local_path_row = QHBoxLayout(); local_path_row.setSpacing(8)
        self.local_path_edit = QLineEdit()
        self.local_path_edit.setPlaceholderText("Optional — e.g. D:\\MyInventoryData")
        local_path_row.addWidget(self.local_path_edit)
        btn_local_browse = QPushButton("Browse…")
        btn_local_browse.setObjectName("btn_secondary")
        btn_local_browse.setMinimumWidth(110)
        btn_local_browse.clicked.connect(self._browse_local)
        local_path_row.addWidget(btn_local_browse)
        local_lay.addLayout(local_path_row)
        bl.addWidget(self.local_section)

        # Git-synced sub-section
        self.git_section = QWidget()
        gl = QVBoxLayout(self.git_section)
        gl.setContentsMargins(20, 8, 0, 0)
        gl.setSpacing(10)

        info = QLabel(
            "Sync your inventory across computers using a private GitHub repository.\n"
            "Clone the repo on each machine, then point the app to that folder."
        )
        info.setStyleSheet("color:#666666; font-size:12px; line-height:1.5;")
        info.setWordWrap(True)
        gl.addWidget(info)

        # Repo path row
        path_lbl = QLabel("LOCAL REPO FOLDER")
        path_lbl.setStyleSheet("font-size:10px; font-weight:700; letter-spacing:1px; color:#888888;")
        gl.addWidget(path_lbl)

        path_row = QHBoxLayout(); path_row.setSpacing(8)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("e.g. C:\\Projects\\my-inventory-repo")
        path_row.addWidget(self.path_edit)

        btn_browse = QPushButton("Browse…")
        btn_browse.setObjectName("btn_secondary")
        btn_browse.setMinimumWidth(110)
        btn_browse.clicked.connect(self._browse)
        path_row.addWidget(btn_browse)
        gl.addLayout(path_row)

        # Test button + status on same row
        test_row = QHBoxLayout(); test_row.setSpacing(8)
        self.btn_test = QPushButton("Test Connection")
        self.btn_test.setObjectName("btn_secondary")
        self.btn_test.setFixedWidth(150)
        self.btn_test.clicked.connect(self._test_connection)
        test_row.addWidget(self.btn_test)
        test_row.addStretch()
        gl.addLayout(test_row)

        # Status output box
        self.status_box = QTextEdit()
        self.status_box.setReadOnly(True)
        self.status_box.setFixedHeight(90)
        self.status_box.setStyleSheet(
            "background:#F8F9FA; border:1px solid #E0DDD8; border-radius:4px; "
            "font-family: 'Consolas','Courier New', monospace; font-size:12px; color:#333333;"
        )
        self.status_box.setPlaceholderText("Connection status will appear here…")
        gl.addWidget(self.status_box)

        # Auto-sync
        self.auto_sync_cb = QCheckBox("  Pull latest changes automatically on startup")
        self.auto_sync_cb.setStyleSheet("color:#333333; font-size:13px;")
        gl.addWidget(self.auto_sync_cb)

        bl.addWidget(self.git_section)

        # ── Section: DigiKey API ─────────────────────────────────────────
        dk_section_lbl = QLabel("DigiKey API")
        dk_section_lbl.setStyleSheet(
            "font-size:13px; font-weight:700; color:#1C1E21; "
            "border-bottom: 2px solid #E0DDD8; padding-bottom:6px; margin-top:8px;"
        )
        bl.addWidget(dk_section_lbl)

        dk_info = QLabel(
            "Look up parts on DigiKey to auto-fill details and grab the datasheet link.\n"
            "Register a free app at developer.digikey.com (Product Information API v4) "
            "to get a Client ID/Secret."
        )
        dk_info.setStyleSheet("color:#666666; font-size:12px; line-height:1.5;")
        dk_info.setWordWrap(True)
        bl.addWidget(dk_info)

        dk_id_lbl = QLabel("CLIENT ID")
        dk_id_lbl.setStyleSheet("font-size:10px; font-weight:700; letter-spacing:1px; color:#888888;")
        bl.addWidget(dk_id_lbl)
        self.dk_client_id = QLineEdit()
        self.dk_client_id.setPlaceholderText("DigiKey Client ID")
        bl.addWidget(self.dk_client_id)

        dk_secret_lbl = QLabel("CLIENT SECRET")
        dk_secret_lbl.setStyleSheet("font-size:10px; font-weight:700; letter-spacing:1px; color:#888888;")
        bl.addWidget(dk_secret_lbl)
        self.dk_client_secret = QLineEdit()
        self.dk_client_secret.setPlaceholderText("DigiKey Client Secret")
        self.dk_client_secret.setEchoMode(QLineEdit.Password)
        bl.addWidget(self.dk_client_secret)

        self.dk_sandbox_cb = QCheckBox("  Use DigiKey sandbox API (for testing)")
        self.dk_sandbox_cb.setStyleSheet("color:#333333; font-size:13px;")
        bl.addWidget(self.dk_sandbox_cb)

        dk_test_row = QHBoxLayout(); dk_test_row.setSpacing(8)
        self.btn_dk_test = QPushButton("Test DigiKey Connection")
        self.btn_dk_test.setObjectName("btn_secondary")
        self.btn_dk_test.setFixedWidth(190)
        self.btn_dk_test.clicked.connect(self._test_digikey)
        dk_test_row.addWidget(self.btn_dk_test)
        dk_test_row.addStretch()
        bl.addLayout(dk_test_row)

        self.dk_status_box = QTextEdit()
        self.dk_status_box.setReadOnly(True)
        self.dk_status_box.setFixedHeight(50)
        self.dk_status_box.setStyleSheet(
            "background:#F8F9FA; border:1px solid #E0DDD8; border-radius:4px; "
            "font-family: 'Consolas','Courier New', monospace; font-size:12px; color:#333333;"
        )
        self.dk_status_box.setPlaceholderText("Connection status will appear here…")
        bl.addWidget(self.dk_status_box)

        bl.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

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
        is_git = s.get("storage_mode") == "git"
        self.rb_storage_git.setChecked(is_git)
        self.rb_storage_local.setChecked(not is_git)
        self.local_path_edit.setText(s.get("local_data_path", ""))
        self.path_edit.setText(s.get("repo_path", ""))
        self.auto_sync_cb.setChecked(s.get("auto_sync", False))
        self.dk_client_id.setText(s.get("digikey_client_id", ""))
        self.dk_client_secret.setText(s.get("digikey_client_secret", ""))
        self.dk_sandbox_cb.setChecked(s.get("digikey_sandbox", False))
        self._on_storage_mode_changed()

    def _on_storage_mode_changed(self):
        is_local = self.rb_storage_local.isChecked()
        self.local_section.setVisible(is_local)
        self.git_section.setVisible(not is_local)

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select your cloned Git repo folder",
            self.path_edit.text() or ""
        )
        if folder:
            self.path_edit.setText(folder)

    def _browse_local(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select a folder to store your inventory data",
            self.local_path_edit.text() or ""
        )
        if folder:
            self.local_path_edit.setText(folder)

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

    def _test_digikey(self):
        client_id     = self.dk_client_id.text().strip()
        client_secret = self.dk_client_secret.text().strip()
        sandbox       = self.dk_sandbox_cb.isChecked()

        self.btn_dk_test.setText("Testing…")
        self.btn_dk_test.setEnabled(False)
        self._set_dk_status("Checking…")

        self._dk_worker = GitWorker(self._run_dk_test, client_id, client_secret, sandbox)
        self._dk_worker.done.connect(self._on_dk_test_done)
        self._dk_worker.start()

    @staticmethod
    def _run_dk_test(client_id, client_secret, sandbox):
        try:
            return git_sync.SyncResult(True, digikey_api.test_credentials(client_id, client_secret, sandbox))
        except digikey_api.DigiKeyError as e:
            return git_sync.SyncResult(False, str(e))

    def _on_dk_test_done(self, result):
        self.btn_dk_test.setText("Test DigiKey Connection")
        self.btn_dk_test.setEnabled(True)
        self._set_dk_status(result.message, ok=result.success)

    def _set_dk_status(self, text: str, ok: bool = True):
        colour = "#1a7f37" if ok else "#cc0000"
        self.dk_status_box.setStyleSheet(
            f"background:#F8F9FA; border:1px solid #E0DDD8; border-radius:4px; "
            f"font-family:'Consolas','Courier New',monospace; font-size:12px; color:{colour};"
        )
        self.dk_status_box.setPlainText(text)

    def _save(self):
        s = cfg.load()
        s["storage_mode"]    = "git" if self.rb_storage_git.isChecked() else "local"
        s["local_data_path"] = self.local_path_edit.text().strip()
        s["repo_path"]  = self.path_edit.text().strip()
        s["auto_sync"]  = self.auto_sync_cb.isChecked()
        s["digikey_client_id"]     = self.dk_client_id.text().strip()
        s["digikey_client_secret"] = self.dk_client_secret.text().strip()
        s["digikey_sandbox"]       = self.dk_sandbox_cb.isChecked()
        cfg.save(s)
        self.accept()
