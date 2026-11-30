"""Admin login. Accounts live in secrets as `[admin.accounts]  username = "<hash>"`.

Hashes come from `python scripts/hash_password.py`, so no plain password is ever stored.
"""
import base64
import hashlib
import hmac
import secrets
import time

import streamlit as st

from unisdb.i18n import t

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
MAX_FAILURES = 5
LOCKOUT_SECONDS = 300


def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"{ALGORITHM}${iterations}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def check_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt, digest = stored.split("$")
        if algorithm != ALGORITHM:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(iterations))
        return hmac.compare_digest(actual, base64.b64decode(digest))
    except (ValueError, TypeError):
        return False


@st.cache_resource
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe())


def _accounts() -> dict:
    try:
        return dict(st.secrets["admin"]["accounts"])
    except (KeyError, FileNotFoundError):
        return {}


def current_admin() -> str | None:
    return st.session_state.get("admin_user")


def logout():
    st.session_state.pop("admin_user", None)


def require_admin() -> str:
    """Show the login form and stop the page until someone logs in. Returns the username."""
    if user := current_admin():
        return user

    state = st.session_state
    accounts = _accounts()
    st.title(t("nav_admin"))
    if not accounts:
        st.error(t("admin_no_accounts"))
        st.stop()

    failures, last_failure = state.get("login_failures", 0), state.get("login_last_failure", 0.0)
    if failures >= MAX_FAILURES:
        wait = int(LOCKOUT_SECONDS - (time.time() - last_failure))
        if wait > 0:
            st.error(t("admin_locked", minutes=wait // 60 + 1))
            st.stop()
        state.login_failures = 0

    with st.form("admin_login"):
        username = st.text_input(t("admin_username"))
        password = st.text_input(t("admin_password"), type="password")
        sent = st.form_submit_button(t("admin_login"), type="primary", icon=":material/login:")
    if sent:
        username = username.strip()
        # Exactly one hash check either way, so a wrong username takes as long as a wrong password.
        password_ok = check_password(password, accounts.get(username) or _dummy_hash())
        if username in accounts and password_ok:
            state.admin_user = username
            state.login_failures = 0
            st.rerun()
        state.login_failures = state.get("login_failures", 0) + 1
        state.login_last_failure = time.time()
        st.error(t("admin_bad_login"))
    st.stop()
