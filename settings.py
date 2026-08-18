"""
settings.py  –  Persistent app settings stored in settings.json
                next to main.py
"""

import json
from pathlib import Path

SETTINGS_PATH = Path(__file__).resolve().parent / "settings.json"

DEFAULTS = {
    "repo_path":    "",        # absolute path to the cloned git repo folder
    "auto_sync":    False,     # pull on startup
    "git_name":     "",        # optional: git user.name override
    "git_email":    "",        # optional: git user.email override
}


def load() -> dict:
    if SETTINGS_PATH.exists():
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            # merge with defaults so new keys are always present
            return {**DEFAULTS, **data}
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
