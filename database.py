"""
database.py  –  SQLite backend for Electronics Inventory
Tables:
  categories  – hierarchical (parent_id = NULL → top-level)
  parts       – one row per component
  attachments – many datasheets/files per part
"""

import sqlite3
import os
from pathlib import Path

_DEFAULT_DB = Path(__file__).parent / "data" / "inventory.db"


def _get_db_path() -> Path:
    """
    Return the active DB path, based on the configured storage mode:
      - "git":   data/inventory.db inside the configured Git repo folder
      - "local": inventory.db inside the configured custom folder, if any
    Falls back to the bundled data/ folder if nothing is configured.
    """
    try:
        import settings as cfg
        mode = cfg.get("storage_mode")
        if mode == "git":
            repo = cfg.get("repo_path")
            if repo:
                p = Path(repo) / "data" / "inventory.db"
                p.parent.mkdir(parents=True, exist_ok=True)
                return p
        else:
            folder = cfg.get("local_data_path")
            if folder:
                p = Path(folder) / "inventory.db"
                p.parent.mkdir(parents=True, exist_ok=True)
                return p
    except Exception:
        pass
    return _DEFAULT_DB


def get_connection() -> sqlite3.Connection:
    db_path = _get_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row          # access columns by name
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables if they do not exist, then seed demo data on first run."""
    db_path = _get_db_path()
    db_path.parent.mkdir(exist_ok=True)
    first_run = not db_path.exists()

    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS categories (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT    NOT NULL,
            parent_id INTEGER REFERENCES categories(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS parts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT    NOT NULL,
            description  TEXT    DEFAULT '',
            quantity     INTEGER DEFAULT 0,
            location     TEXT    DEFAULT '',
            manufacturer TEXT    DEFAULT '',
            part_number  TEXT    DEFAULT '',
            value        TEXT    DEFAULT '',
            package      TEXT    DEFAULT '',
            notes        TEXT    DEFAULT '',
            image_path   TEXT    DEFAULT '',
            category_id  INTEGER REFERENCES categories(id) ON DELETE SET NULL,
            created_at   TEXT    DEFAULT (datetime('now')),
            updated_at   TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS attachments (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            part_id   INTEGER NOT NULL REFERENCES parts(id) ON DELETE CASCADE,
            label     TEXT    NOT NULL DEFAULT 'Datasheet',
            file_path TEXT    NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_parts_category   ON parts(category_id);
        CREATE INDEX IF NOT EXISTS idx_parts_name       ON parts(name);
        CREATE INDEX IF NOT EXISTS idx_attach_part      ON attachments(part_id);
        """)

    if first_run:
        _seed_demo_data()


def _seed_demo_data():
    """Insert a handful of demo parts so the app isn't empty on first launch."""
    cats = [
        ("Passive Components", None),
        ("Active Components", None),
        ("Connectors", None),
        ("Semiconductors", None),
    ]
    sub = [
        ("Resistors",   1), ("Capacitors",  1), ("Inductors", 1),
        ("Op-Amps",     2), ("Transistors", 2), ("Microcontrollers", 2),
        ("IC Logic",    4),
        ("Pin Headers", 3), ("JST",         3),
    ]
    with get_connection() as conn:
        conn.executemany("INSERT INTO categories (name, parent_id) VALUES (?,?)", cats)
        conn.executemany("INSERT INTO categories (name, parent_id) VALUES (?,?)", sub)

        demo_parts = [
            ("10kΩ Resistor",      "General purpose SMD resistor",           100, "Drawer A1", "Yageo",    "RC0402FR-0710KL", "10kΩ", "0402", "", "", 5),
            ("100nF Capacitor",    "Decoupling capacitor",                    50,  "Drawer A2", "Murata",   "GRM155R71C104KA88D", "100nF", "0402", "", "", 6),
            ("ATmega328P",         "8-bit AVR microcontroller",               10,  "Shelf B1",  "Microchip","ATMEGA328P-AU", "", "TQFP-32", "Used in Arduino Uno", "", 10),
            ("LM358 Op-Amp",       "Dual general-purpose op-amp",             25,  "Drawer C3", "Texas Instruments", "LM358DR", "", "SOIC-8", "", "", 8),
            ("2N2222 Transistor",  "NPN BJT general purpose",                 75,  "Drawer C2", "ON Semi",  "2N2222AG", "", "TO-92", "", "", 9),
            ("2x20 Pin Header",    "2.54mm male pin header",                  30,  "Box D1",    "Generic",  "PH254-2x20", "", "THT", "", "", 12),
            ("1µH Inductor",       "Power inductor, 2A rated",                15,  "Drawer A3", "Bourns",   "SRR1260-1R0Y", "1µH", "SMD", "", "", 7),
            ("74HC595 Shift Reg.", "8-bit serial-in parallel-out",            20,  "Drawer C4", "NXP",      "74HC595D", "", "SOIC-16", "3.3V/5V compatible", "", 11),
        ]
        conn.executemany("""
            INSERT INTO parts
              (name, description, quantity, location, manufacturer,
               part_number, value, package, notes, image_path, category_id)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, demo_parts)


# ─── Category CRUD ────────────────────────────────────────────────────────────

def get_all_categories():
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, parent_id FROM categories ORDER BY parent_id NULLS FIRST, name"
        ).fetchall()


def add_category(name: str, parent_id=None):
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO categories (name, parent_id) VALUES (?,?)", (name, parent_id)
        )
        return cur.lastrowid


def delete_category(cat_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM categories WHERE id=?", (cat_id,))


def rename_category(cat_id: int, new_name: str):
    with get_connection() as conn:
        conn.execute("UPDATE categories SET name=? WHERE id=?", (new_name, cat_id))


# ─── Parts CRUD ───────────────────────────────────────────────────────────────

def get_parts(category_id=None, search: str = ""):
    """Return parts filtered by category and/or search string."""
    sql = """
        SELECT p.*, c.name AS category_name
        FROM parts p
        LEFT JOIN categories c ON p.category_id = c.id
        WHERE 1=1
    """
    params = []

    if category_id is not None:
        # include parts in sub-categories as well
        ids = _get_category_ids_recursive(category_id)
        placeholders = ",".join("?" * len(ids))
        sql += f" AND p.category_id IN ({placeholders})"
        params.extend(ids)

    if search.strip():
        term = f"%{search.strip()}%"
        sql += """ AND (
            p.name        LIKE ? OR
            p.description LIKE ? OR
            p.manufacturer LIKE ? OR
            p.part_number LIKE ? OR
            p.value       LIKE ? OR
            p.location    LIKE ?
        )"""
        params.extend([term] * 6)

    sql += " ORDER BY p.name"
    with get_connection() as conn:
        return conn.execute(sql, params).fetchall()


def _get_category_ids_recursive(root_id: int) -> list[int]:
    """Return root_id + all descendant category IDs."""
    all_cats = get_all_categories()
    result = [root_id]
    changed = True
    while changed:
        changed = False
        for c in all_cats:
            if c["parent_id"] in result and c["id"] not in result:
                result.append(c["id"])
                changed = True
    return result


def get_part(part_id: int):
    with get_connection() as conn:
        return conn.execute(
            "SELECT p.*, c.name AS category_name FROM parts p "
            "LEFT JOIN categories c ON p.category_id = c.id WHERE p.id=?",
            (part_id,)
        ).fetchone()


def _coerce(col: str, val):
    """Return None for FK / integer fields when value is empty/falsy."""
    if col == "category_id":
        return int(val) if val else None
    if col == "quantity":
        return int(val) if val != "" else 0
    return val if val is not None else ""


def add_part(data: dict) -> int:
    cols = ["name","description","quantity","location","manufacturer",
            "part_number","value","package","notes","image_path","category_id"]
    values = [_coerce(c, data.get(c, "")) for c in cols]
    with get_connection() as conn:
        cur = conn.execute(
            f"INSERT INTO parts ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})",
            values
        )
        return cur.lastrowid


def update_part(part_id: int, data: dict):
    cols = ["name","description","quantity","location","manufacturer",
            "part_number","value","package","notes","image_path","category_id"]
    set_clause = ", ".join(f"{c}=?" for c in cols) + ", updated_at=datetime('now')"
    values = [_coerce(c, data.get(c, "")) for c in cols] + [part_id]
    with get_connection() as conn:
        conn.execute(f"UPDATE parts SET {set_clause} WHERE id=?", values)


def delete_part(part_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM parts WHERE id=?", (part_id,))


# ─── Attachments ──────────────────────────────────────────────────────────────

def get_attachments(part_id: int):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM attachments WHERE part_id=? ORDER BY id", (part_id,)
        ).fetchall()


def add_attachment(part_id: int, label: str, file_path: str):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO attachments (part_id, label, file_path) VALUES (?,?,?)",
            (part_id, label, file_path)
        )


def delete_attachment(attach_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM attachments WHERE id=?", (attach_id,))


# ─── Stats ────────────────────────────────────────────────────────────────────

def get_stats() -> dict:
    with get_connection() as conn:
        total_parts    = conn.execute("SELECT COUNT(*) FROM parts").fetchone()[0]
        total_qty      = conn.execute("SELECT COALESCE(SUM(quantity),0) FROM parts").fetchone()[0]
        total_cats     = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        total_attachments = conn.execute("SELECT COUNT(*) FROM attachments").fetchone()[0]
    return {
        "parts": total_parts,
        "quantity": total_qty,
        "categories": total_cats,
        "attachments": total_attachments,
    }
