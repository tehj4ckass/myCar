import sqlite3
import streamlit as st

DB_PATH = "/data/id3_data.db"

@st.cache_resource
def get_conn():
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)

def latest(topic_suffix: str):
    try:
        row = get_conn().execute(
            "SELECT payload, timestamp FROM messages WHERE topic LIKE ? ORDER BY timestamp DESC LIMIT 1",
            (f"%{topic_suffix}",),
        ).fetchone()
        return (row[0], row[1]) if row else (None, None)
    except Exception:
        return (None, None)
