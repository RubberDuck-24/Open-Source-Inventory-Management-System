# Inventory Management — Setup Guide

## 1 — Install Python
Download from https://www.python.org/downloads/
- Pick the latest Python 3.x release
- During install: CHECK "Add Python to PATH"

## 2 — Install Git
Download from https://git-scm.com/download/win
- Run the installer, all default options are fine

## 3 — Clone the inventory repo
Open PowerShell and run (replace YOUR-NAME with your Windows username):

    git clone https://github.com/RubberDuck-24/Parts C:\Users\YOUR-NAME\Documents\Projects\electronics_inventory

## 4 — Install Python dependencies
In PowerShell:

    pip install PySide6 Pillow

## 5 — Run the app
    cd C:\Users\YOUR-NAME\Documents\Projects\electronics_inventory
    python main.py

## 6 — Connect to GitHub sync
- Click the gear button top-right in the app
- Browse to the folder you cloned in Step 3
- Click Test Connection (should show green)
- Click Save Settings

## Done!
Use the Sync button whenever you switch between computers.
Pull before you start working, push when you are done.
