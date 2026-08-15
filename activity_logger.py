import sqlite3
import time
import os
from datetime import datetime

import win32gui
import uiautomation as auto

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "activity_log.db")
POLL_INTERVAL_SECONDS = 30


def init_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            window_title TEXT,
            timestamp TEXT,
            chrome_profile TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def get_active_window_title() -> str:
    hwnd = win32gui.GetForegroundWindow()
    title = win32gui.GetWindowText(hwnd)
    return title


def get_chrome_profile_if_applicable(window_title: str) -> str:
    """
    If the foreground window is a Chrome window, use UI Automation to read
    the profile name. Chrome exposes a child PaneControl whose Name is
    "<window title> - <profile name>". We search all direct children for
    one whose Name starts with the window title prefix, since the position
    of this pane among the children is not consistently at index 0.

    Returns "" if the foreground window is not Chrome, or if the profile
    name can't be determined.
    """
    if not window_title.endswith("Google Chrome"):
        return ""

    try:
        hwnd = win32gui.GetForegroundWindow()
        root_control = auto.ControlFromHandle(hwnd)

        if root_control is None:
            return ""

        children = root_control.GetChildren()
        if not children:
            return ""

        prefix = window_title + " - "

        for child in children:
            child_name = child.Name
            if child_name.startswith(prefix):
                profile_name = child_name[len(prefix):]
                return profile_name

        return ""

    except Exception:
        return ""


def log_activity(db_path: str, window_title: str, timestamp: str, chrome_profile: str) -> None:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO activity (window_title, timestamp, chrome_profile) VALUES (?, ?, ?)",
        (window_title, timestamp, chrome_profile),
    )
    conn.commit()
    conn.close()


def main() -> None:
    init_db(DB_PATH)
    print(f"Logging active window every {POLL_INTERVAL_SECONDS} seconds.")
    print(f"Database file: {DB_PATH}")
    print("Press Ctrl+C to stop.")

    try:
        while True:
            title = get_active_window_title()
            timestamp = datetime.now().isoformat(timespec="seconds")
            chrome_profile = get_chrome_profile_if_applicable(title)

            if title:
                log_activity(DB_PATH, title, timestamp, chrome_profile)
                if chrome_profile:
                    print(f"[{timestamp}] Logged: {title} (Chrome profile: {chrome_profile})")
                else:
                    print(f"[{timestamp}] Logged: {title}")
            else:
                print(f"[{timestamp}] No window title detected, skipping.")

            time.sleep(POLL_INTERVAL_SECONDS)
    except KeyboardInterrupt:
        print("\nStopped logging.")


if __name__ == "__main__":
    main()