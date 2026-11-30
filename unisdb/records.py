"""Rules about society records shared by the public pages and the admin page."""
from unisdb.text import clean, compact

TYPES = ["universidad", "escolar", "independiente"]


def split_aliases(text: str) -> list[str]:
    """Comma-separated text -> cleaned aliases, without duplicates."""
    seen, aliases = set(), []
    for a in (clean(x) for x in text.split(",")):
        if a and compact(a) not in seen:
            seen.add(compact(a))
            aliases.append(a)
    return aliases


def other_codes(society: dict) -> list[str]:
    """Acronyms and aliases a society also goes by, without repeating its main code."""
    candidates = [society["society"]["acronym"], society["institution"]["acronym"], *society.get("aliases", [])]
    seen, codes = {compact(society["code"])}, []
    for c in candidates:
        if c and compact(c) not in seen:
            seen.add(compact(c))
            codes.append(c)
    return codes


def find_owner(code: str, societies: list[dict], exclude: str = "") -> dict | None:
    """The society (other than `exclude`) that already uses `code` as its code or an acronym/alias."""
    target = compact(code)
    others = [s for s in societies if s["code"] != exclude]
    # A society's own code beats another society merely sharing it as an institution acronym (UNAM vs PoCu).
    return (next((s for s in others if compact(s["code"]) == target), None)
            or next((s for s in others if target in {compact(c) for c in other_codes(s)}), None))


def code_owner(code: str, societies: list[dict], exclude: str = "") -> dict | None:
    """The society (other than `exclude`) whose main code is `code`. Main codes must be unique."""
    target = compact(code)
    return next((s for s in societies if s["code"] != exclude and compact(s["code"]) == target), None)
