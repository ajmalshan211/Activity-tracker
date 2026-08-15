import sqlite3
import os
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "activity_log.db")
SESSION_GAP_MINUTES = 20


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


def print_session_newest_first(session):
    for window_title, timestamp, chrome_profile in reversed(session):
        if chrome_profile:
            print(f"[{timestamp}] {window_title} (Chrome profile: {chrome_profile})")
        else:
            print(f"[{timestamp}] {window_title}")


def main() -> None:
    rows = fetch_all_activity(DB_PATH)

    if not rows:
        print("No activity logged yet.")
        return

    sessions = group_into_sessions(rows, SESSION_GAP_MINUTES)
    most_recent_session = sessions[-1]

    session_start = most_recent_session[0][1]
    session_end = most_recent_session[-1][1]

    print(f"Most recent session: {session_start} to {session_end}")
    print(f"({len(most_recent_session)} entries)")
    print("-" * 80)

    print_session_newest_first(most_recent_session)


if __name__ == "__main__":
    main()