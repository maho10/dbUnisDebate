"""Create or update an admin account in .streamlit/secrets.toml.

    python scripts/hash_password.py

Asks for a username and password, then adds `username = "<hash>"` under `[admin.accounts]`.
Only the hash is stored, never the password. Run it again to add more admins or change a password.
"""
import getpass
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from unisdb.auth import hash_password  # noqa: E402
from unisdb.db import SECRETS_FILE  # noqa: E402

SECTION = "[admin.accounts]"


def add_account(text: str, username: str, line: str) -> str:
    lines = text.splitlines()
    if SECTION not in (l.strip() for l in lines):
        return text.rstrip() + f"\n\n{SECTION}\n{line}\n"
    start = next(i for i, l in enumerate(lines) if l.strip() == SECTION)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    existing = re.compile(rf"^\s*{re.escape(username)}\s*=")
    for i in range(start + 1, end):
        if existing.match(lines[i]):
            lines[i] = line  # same username: change the password
            return "\n".join(lines) + "\n"
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1  # insert right after the last account, before any blank lines
    lines.insert(end, line)
    return "\n".join(lines) + "\n"


def main():
    username = input("Username: ").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", username):
        sys.exit("Use letters, numbers, '-' or '_' for the username.")
    password = getpass.getpass("Password (hidden while typing): ")
    if len(password) < 10:
        sys.exit("Use at least 10 characters.")
    if getpass.getpass("Repeat password: ") != password:
        sys.exit("Passwords don't match.")

    line = f'{username} = "{hash_password(password)}"'
    text = SECRETS_FILE.read_text(encoding="utf-8") if SECRETS_FILE.exists() else ""
    updated = add_account(text, username, line)
    tomllib.loads(updated)  # never write a secrets file Streamlit can't read
    SECRETS_FILE.write_text(updated, encoding="utf-8")
    print(f"\nSaved admin '{username}' in {SECRETS_FILE}")
    print("On Streamlit Cloud, paste the [admin.accounts] section into the app's Secrets too.")


if __name__ == "__main__":
    main()
