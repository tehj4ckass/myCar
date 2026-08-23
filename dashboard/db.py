import os
import sqlite3
import streamlit as st

DB_PATH = os.environ.get("DB_PATH", "/data/polestar_data.db")

@st.cache_resource
def get_conn():
    try:
        return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    except sqlite3.OperationalError:
        # DB file doesn't exist yet (catcher hasn't written its first message,
        # and our mount is read-only so we can't create it). Serve an empty
        # in-memory DB with the same schema so the pages render gracefully
        # instead of crashing on the first query.
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS messages "
            "(id INTEGER PRIMARY KEY, timestamp TEXT, topic TEXT, payload TEXT)"
        )
        return conn

def latest(topic_suffix: str):
    try:
        row = get_conn().execute(
            "SELECT payload, timestamp FROM messages WHERE topic LIKE ? ORDER BY timestamp DESC LIMIT 1",
            (f"%{topic_suffix}",),
        ).fetchone()
        return (row[0], row[1]) if row else (None, None)
    except Exception:
        return (None, None)
