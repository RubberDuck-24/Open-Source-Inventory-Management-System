"""
settings.py  –  Persistent app settings stored in settings.json
                next to main.py
"""

import json
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parent / "settings.json"

DEFAULTS = {
    "storage_mode": "local",   # "local" (plain folder) or "git" (synced repo)
    "local_data_path": "",     # optional custom folder for local storage mode
    "repo_path":    "",        # absolute path to the cloned git repo folder (git mode)
    "auto_sync":    False,     # pull on startup
    "git_name":     "",        # optional: git user.name override
    "git_email":    "",        # optional: git user.email override

    "digikey_client_id":     "",     # DigiKey developer app Client ID
    "digikey_client_secret": "",     # DigiKey developer app Client Secret
    "digikey_sandbox":       False,  # use DigiKey's sandbox API instead of production
}


def load() -> dict:
    if SETTINGS_PATH.exists():
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            # merge with defaults so new keys are always present
            merged = {**DEFAULTS, **data}
            # existing configs that set a repo_path before storage_mode existed
            # should keep behaving as git-synced, not silently switch to local
            if "storage_mode" not in data and data.get("repo_path"):
                merged["storage_mode"] = "git"
            return merged
        except Exception:
            pass
    return dict(DEFAULTS)


def save(settings: dict):
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


def get(key: str):
    return load().get(key, DEFAULTS.get(key))


def set_value(key: str, value):
    s = load()
    s[key] = value
    save(s)
