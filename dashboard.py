import threading
import time
import sqlite3
import os
from datetime import datetime, timedelta
from collections import Counter

import customtkinter as ctk

import win32gui
import uiautomation as auto

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "activity_log.db")
POLL_INTERVAL_SECONDS = 30
SESSION_GAP_MINUTES = 20

# --- Color palette (dark, cyan-accented, "futuristic" theme) ---
COLOR_BG = "#0a0e14"
COLOR_PANEL = "#0f1620"
COLOR_PANEL_BORDER = "#1c2a38"
COLOR_ACCENT = "#22d3ee"
COLOR_TEXT_MAIN = "#e5f2f7"
COLOR_TEXT_DIM = "#5f7381"
COLOR_GREEN = "#34d399"
COLOR_RED = "#f87171"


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


def fetch_all_activity(db_path: str):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT window_title, timestamp, chrome_profile FROM activity ORDER BY timestamp ASC"
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


def group_into_sessions(rows, gap_minutes: int):
    """
    rows: list of (window_title, timestamp_str, chrome_profile), sorted ascending by timestamp.
    Returns a list of sessions, where each session is a list of the same tuples,
    in ascending timestamp order within the session.
    A new session starts whenever the gap between consecutive entries exceeds gap_minutes.
    """
    if not rows:
        return []

    sessions = []
    current_session = [rows[0]]

    gap_threshold = timedelta(minutes=gap_minutes)

    for i in range(1, len(rows)):
        previous_timestamp = datetime.fromisoformat(rows[i - 1][1])
        current_timestamp = datetime.fromisoformat(rows[i][1])

        if current_timestamp - previous_timestamp > gap_threshold:
            sessions.append(current_session)
            current_session = [rows[i]]
        else:
            current_session.append(rows[i])

    sessions.append(current_session)
    return sessions


def compute_stats(rows, sessions):
    """
    rows: all activity rows, ascending by timestamp: (window_title, timestamp_str, chrome_profile)
    sessions: list of sessions (each a list of rows), as returned by group_into_sessions

    Returns a dict with:
      - total_entries: int
      - most_used_title: (title, count) or None if no rows
      - sessions_today: int
    """
    total_entries = len(rows)

    if total_entries == 0:
        return {
            "total_entries": 0,
            "most_used_title": None,
            "sessions_today": 0,
        }

    title_counts = Counter(row[0] for row in rows)
    most_used_title = title_counts.most_common(1)[0]  # (title, count)

    today_date = datetime.now().date()
    sessions_today = 0
    for session in sessions:
        session_dates = {datetime.fromisoformat(row[1]).date() for row in session}
        if today_date in session_dates:
            sessions_today += 1

    return {
        "total_entries": total_entries,
        "most_used_title": most_used_title,
        "sessions_today": sessions_today,
    }


class ActivityLoggerThread(threading.Thread):
    """
    Runs the logging loop on a background thread so the UI stays responsive.
    Uses a threading.Event as a stop signal instead of killing the thread
    forcibly (Python threads can't be force-killed safely).
    """

    def __init__(self):
        super().__init__(daemon=True)
        self._stop_event = threading.Event()

    def run(self):
        while not self._stop_event.is_set():
            title = get_active_window_title()
            timestamp = datetime.now().isoformat(timespec="seconds")
            chrome_profile = get_chrome_profile_if_applicable(title)

            if title:
                log_activity(DB_PATH, title, timestamp, chrome_profile)

            for _ in range(POLL_INTERVAL_SECONDS):
                if self._stop_event.is_set():
                    break
                time.sleep(1)

    def stop(self):
        self._stop_event.set()


class DashboardApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")

        self.title("Activity Tracker")
        self.geometry("700x650")
        self.configure(fg_color=COLOR_BG)

        self.logger_thread = None

        self._build_header()
        self._build_stats_panel()
        self._build_session_panel()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.refresh_session_view()

    def _build_header(self):
        header_frame = ctk.CTkFrame(
            self, fg_color=COLOR_PANEL, border_width=1, border_color=COLOR_PANEL_BORDER,
            corner_radius=10
        )
        header_frame.pack(fill="x", padx=20, pady=(20, 10))

        title_label = ctk.CTkLabel(
            header_frame, text="ACTIVITY TRACKER",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=COLOR_TEXT_MAIN
        )
        title_label.pack(side="left", padx=20, pady=15)

        self.status_dot = ctk.CTkLabel(
            header_frame, text="●", font=ctk.CTkFont(size=16), text_color=COLOR_RED
        )
        self.status_dot.pack(side="right", padx=(0, 5), pady=15)

        self.status_label = ctk.CTkLabel(
            header_frame, text="LOGGING OFF",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLOR_TEXT_DIM
        )
        self.status_label.pack(side="right", padx=(0, 5), pady=15)

        self.toggle_button = ctk.CTkButton(
            header_frame, text="Start Logging", command=self.toggle_logging,
            fg_color=COLOR_ACCENT, hover_color="#1ab8d6", text_color="#0a0e14",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            corner_radius=8, width=140
        )
        self.toggle_button.pack(side="right", padx=20, pady=15)

    def _build_stats_panel(self):
        stats_frame = ctk.CTkFrame(
            self, fg_color=COLOR_PANEL, border_width=1, border_color=COLOR_PANEL_BORDER,
            corner_radius=10
        )
        stats_frame.pack(fill="x", padx=20, pady=10)

        stats_title = ctk.CTkLabel(
            stats_frame, text="STATS",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=COLOR_TEXT_DIM
        )
        stats_title.pack(anchor="w", padx=20, pady=(15, 5))

        cards_frame = ctk.CTkFrame(stats_frame, fg_color="transparent")
        cards_frame.pack(fill="x", padx=20, pady=(0, 15))
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.total_entries_value = self._build_stat_card(cards_frame, "TOTAL ENTRIES", "0", 0)
        self.most_used_value = self._build_stat_card(cards_frame, "MOST-USED WINDOW", "-", 1)
        self.sessions_today_value = self._build_stat_card(cards_frame, "SESSIONS TODAY", "0", 2)

    def _build_stat_card(self, parent, label_text, initial_value, column):
        card = ctk.CTkFrame(
            parent, fg_color=COLOR_BG, border_width=1, border_color=COLOR_PANEL_BORDER,
            corner_radius=8
        )
        card.grid(row=0, column=column, sticky="nsew", padx=6)

        label = ctk.CTkLabel(
            card, text=label_text, font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"),
            text_color=COLOR_TEXT_DIM
        )
        label.pack(padx=12, pady=(10, 2))

        value_label = ctk.CTkLabel(
            card, text=initial_value, font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color=COLOR_ACCENT, wraplength=180, justify="center"
        )
        value_label.pack(padx=12, pady=(0, 10))

        return value_label

    def _build_session_panel(self):
        session_frame = ctk.CTkFrame(
            self, fg_color=COLOR_PANEL, border_width=1, border_color=COLOR_PANEL_BORDER,
            corner_radius=10
        )
        session_frame.pack(fill="both", expand=True, padx=20, pady=(10, 20))

        header_row = ctk.CTkFrame(session_frame, fg_color="transparent")
        header_row.pack(fill="x", padx=20, pady=(15, 5))

        session_title = ctk.CTkLabel(
            header_row, text="MOST RECENT SESSION",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=COLOR_TEXT_DIM
        )
        session_title.pack(side="left")

        self.refresh_button = ctk.CTkButton(
            header_row, text="Refresh", command=self.refresh_session_view,
            fg_color=COLOR_PANEL_BORDER, hover_color="#28394a", text_color=COLOR_TEXT_MAIN,
            font=ctk.CTkFont(family="Segoe UI", size=11), corner_radius=6,
            width=80, height=26
        )
        self.refresh_button.pack(side="right")

        self.session_range_label = ctk.CTkLabel(
            session_frame, text="", font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color=COLOR_TEXT_DIM
        )
        self.session_range_label.pack(anchor="w", padx=20, pady=(0, 10))

        self.session_textbox = ctk.CTkTextbox(
            session_frame, fg_color=COLOR_BG, text_color=COLOR_TEXT_MAIN,
            font=ctk.CTkFont(family="Consolas", size=11),
            corner_radius=8, border_width=1, border_color=COLOR_PANEL_BORDER
        )
        self.session_textbox.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.session_textbox.configure(state="disabled")

    def toggle_logging(self):
        if self.logger_thread is None or not self.logger_thread.is_alive():
            self.logger_thread = ActivityLoggerThread()
            self.logger_thread.start()
            self.status_label.configure(text="LOGGING ON", text_color=COLOR_GREEN)
            self.status_dot.configure(text_color=COLOR_GREEN)
            self.toggle_button.configure(text="Stop Logging")
        else:
            self.logger_thread.stop()
            self.status_label.configure(text="LOGGING OFF", text_color=COLOR_TEXT_DIM)
            self.status_dot.configure(text_color=COLOR_RED)
            self.toggle_button.configure(text="Start Logging")

    def refresh_session_view(self):
        rows = fetch_all_activity(DB_PATH)

        self.session_textbox.configure(state="normal")
        self.session_textbox.delete("1.0", "end")

        if not rows:
            self.session_range_label.configure(text="No activity logged yet.")
            self.session_textbox.configure(state="disabled")
            self.total_entries_value.configure(text="0")
            self.most_used_value.configure(text="-")
            self.sessions_today_value.configure(text="0")
            return

        sessions = group_into_sessions(rows, SESSION_GAP_MINUTES)
        most_recent_session = sessions[-1]

        session_start = most_recent_session[0][1]
        session_end = most_recent_session[-1][1]

        self.session_range_label.configure(
            text=f"{session_start}  →  {session_end}   ({len(most_recent_session)} entries)"
        )

        for window_title, timestamp, chrome_profile in reversed(most_recent_session):
            if chrome_profile:
                line = f"[{timestamp}] {window_title}  (Chrome: {chrome_profile})\n"
            else:
                line = f"[{timestamp}] {window_title}\n"
            self.session_textbox.insert("end", line)

        self.session_textbox.configure(state="disabled")

        stats = compute_stats(rows, sessions)

        self.total_entries_value.configure(text=str(stats["total_entries"]))

        if stats["most_used_title"] is not None:
            title, count = stats["most_used_title"]
            display_title = title if len(title) <= 40 else title[:37] + "..."
            self.most_used_value.configure(text=f"{display_title}\n({count}x)")
        else:
            self.most_used_value.configure(text="-")

        self.sessions_today_value.configure(text=str(stats["sessions_today"]))

    def on_close(self):
        if self.logger_thread is not None and self.logger_thread.is_alive():
            self.logger_thread.stop()
        self.destroy()


def main():
    init_db(DB_PATH)
    app = DashboardApp()
    app.mainloop()


if __name__ == "__main__":
    main()