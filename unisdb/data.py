from datetime import datetime, timezone

import streamlit as st

from unisdb.db import connect

CACHE_SECONDS = 600


@st.cache_resource
def get_db():
    secrets = st.secrets["mongo"]
    return connect(secrets["uri"], secrets["db"])


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False)
def load_societies() -> list[dict]:
    return list(get_db()["societies"].find({}, {"_id": 0}))


def refresh_societies():
    load_societies.clear()


def add_suggestion(suggestion: dict):
    """Store a user suggestion for an admin to review; it never touches `societies` directly."""
    doc = {**suggestion, "status": "pending", "created_at": datetime.now(timezone.utc)}
    get_db()["suggestions"].insert_one(doc)