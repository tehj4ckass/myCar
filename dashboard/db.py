import sqlite3
import streamlit as st

DB_PATH = "/data/id3_data.db"

@st.cache_resource
def get_conn():
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
