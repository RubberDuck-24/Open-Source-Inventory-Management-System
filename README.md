<div align="center">

# PartVault

**A clean, fast desktop inventory manager for electronics components**

Built with Python · PySide6 · SQLite

![Python](https://img.shields.io/badge/Python-3.10+-blue?style=flat-square&logo=python)
![PySide6](https://img.shields.io/badge/PySide6-6.x-green?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-lightgrey?style=flat-square)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-informational?style=flat-square)

</div>

---

## What is PartVault?

PartVault is a lightweight desktop app for organising your electronics component inventory. If you design or repair electronics and have drawers full of resistors, capacitors, ICs, and connectors with no system to track them — this is built for you.

Everything runs locally. No cloud account, no subscription, no browser required. Your data lives in a single SQLite file you fully control, and optionally syncs across multiple computers via a private GitHub repository.

---

## Features

- **Component library** — store parts with name, value, package, manufacturer, part number, location, quantity, description and notes
- **Photo support** — attach a photo to each component for quick visual identification
- **Datasheet linking** — attach PDF datasheets or any file, open them in one click
- **Categories & sub-categories** — organise parts into a tree (e.g. Passive Components → Resistors)
- **Live search** — filter across name, value, manufacturer and location as you type
- **Quantity colour coding** — red for out of stock, amber for low stock
- **Git sync** — sync your inventory across multiple computers using a private GitHub repo
- **Auto-sync on startup** — optionally pull latest changes every time you open the app
- **Clean UI** — light professional theme, three-panel layout with detail sidebar

---

## Screenshots

> *Coming soon — add a screenshot of your running app here*

---

## Requirements

- Python 3.10 or newer
- Git (only needed for multi-machine sync)

---

## Installation

**1 — Clone the repo**
```bash
git clone https://github.com/YOUR-USERNAME/PartVault
cd PartVault
```

**2 — Install dependencies**
```bash
pip install PySide6 Pillow
```

**3 — Run**
```bash
python main.py
```

The app creates a `data/inventory.db` database on first launch and seeds it with a handful of demo parts so you can immediately see how it works.

---

## Multi-machine sync (optional)

PartVault can sync your inventory across computers using a private GitHub repository.

**Setup (one time per machine):**

1. Create a private repo on GitHub
2. Clone it locally
3. Open the app → click the **⚙** gear button → browse to the cloned folder → **Test Connection** → **Save**

**Daily use:**

- Click **↕ Sync** before you start working on a new machine
- Click **↕ Sync** again when you're done

Since SQLite is a binary file, the rule is simple — **one machine at a time**. Always sync before switching. For a solo user this is no problem in practice.

---

## Project structure

```
PartVault/
├── main.py                  ← Entry point
├── database.py              ← SQLite backend, all queries
├── settings.py              ← Reads/writes settings.json
├── git_sync.py              ← Git pull/push operations
├── style.py                 ← App stylesheet
├── requirements.txt
└── ui/
    ├── main_window.py       ← Main layout (sidebar, table, detail panel)
    ├── part_dialog.py       ← Add / Edit part form
    ├── category_dialog.py   ← Category manager
    └── settings_dialog.py   ← Settings (Git repo path, auto-sync)
```

---

## Roadmap

- [ ] CSV / Excel bulk import
- [ ] Low-stock dashboard view
- [ ] Export to CSV
- [ ] Barcode / QR label printing
- [ ] Octopart / Mouser / Digikey price lookup

---

## Contributing

Contributions are welcome. Open an issue to discuss what you'd like to change, or submit a pull request directly for small fixes.

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<div align="center">
Built for electronics makers, repairers, and designers who want a simple, no-nonsense parts database.
</div>
