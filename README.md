# Activity Tracker

A Windows desktop app that logs what you're working on — active window titles, Chrome profile detection, and session grouping — to help you reconstruct "what was I working on?" later.

## Features

- Logs the currently focused window title every 30 seconds to a local SQLite database
- Detects which Chrome profile is active (for users with multiple Chrome accounts)
- Groups logged activity into "sessions" (a 20+ minute gap starts a new session)
- Dark, futuristic desktop dashboard (built with `customtkinter`) showing:
  - Start/Stop logging control
  - Stats: total entries logged, most-used window, sessions today
  - Most recent session viewer (newest entries first)

## Requirements

- Windows 10/11
- Python 3.11+

## Installation

pip install pywin32 psutil uiautomation customtkinter pyinstaller


## Usage

Run the dashboard app:

python dashboard.py


Click **Start Logging** to begin tracking your active window every 30 seconds. Click **Refresh** to update the session viewer and stats. Click **Stop Logging** to pause tracking.

### Command-line tools

- `session_summary.py` — prints the most recent session to the console (no UI)
- `inspect_chrome_ui.py` — diagnostic tool used to inspect Chrome's UI Automation tree (used during development to find the profile-name control; not needed for normal use)

## Building a standalone .exe

python -m PyInstaller --onefile --windowed --name ActivityTracker dashboard.py


The executable will be created in the `dist/` folder.

## Data storage

All activity is logged locally to `activity_log.db` (SQLite) in the project folder. This file is not committed to the repository (see `.gitignore`) since it contains your personal activity history.

## How Chrome profile detection works

Chrome runs as a single shared process across all profile windows, so profile info can't be read from the process command line. Instead, this app uses Windows UI Automation (`uiautomation` library) to read the profile name from Chrome's window control tree. This relies on an internal, undocumented Chrome UI pattern, so it may break in future Chrome updates.
