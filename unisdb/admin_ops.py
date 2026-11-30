"""Admin writes. Every change to `societies` goes through here and leaves a trace:
approved/rejected suggestions keep who reviewed them, direct edits go to the `audit` collection.

Functions return an error message key (for t()) plus format kwargs, or None on success.
"""
from datetime import datetime, timezone

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from unisdb.data import get_db, refresh_societies
from unisdb.records import TYPES, code_owner, find_owner, other_codes
from unisdb.text import compact

Problem = tuple[str, dict] | None


def _now():
    return datetime.now(timezone.utc)


def all_societies() -> list[dict]:
    """Fresh from the DB (the public pages use a cached copy)."""
    return list(get_db()["societies"].find({}, {"_id": 0}))


def pending_suggestions() -> list[dict]:
    return list(get_db()["suggestions"].find({"status": "pending"}).sort("created_at", 1))


def reviewed_suggestions(limit: int = 300) -> list[dict]:
    return list(get_db()["suggestions"].find({"status": {"$ne": "pending"}}).sort("reviewed_at", -1).limit(limit))


def audit_entries(limit: int = 300) -> list[dict]:
    return list(get_db()["audit"].find({}, {"_id": 0}).sort("at", -1).limit(limit))


def _audit(user: str, action: str, code: str, before: dict | None, after: dict | None):
    get_db()["audit"].insert_one({"at": _now(), "user": user, "action": action, "code": code,
                                  "before": before, "after": after})


# --- Checking a suggestion against the current data -------------------------------------------------

def problems(suggestion: dict, societies: list[dict]) -> list[tuple[str, dict]]:
    """Reasons a pending suggestion can't be applied as-is right now (data may have changed since it was sent)."""
    by_code = {s["code"]: s for s in societies}
    kind, found = suggestion["kind"], []
    target = by_code.get(suggestion.get("target_code", ""))
    if kind in ("alias", "correction", "verify") and not target:
        return [("problem_target_gone", {"code": suggestion.get("target_code")})]

    if kind == "alias":
        known = {compact(c) for c in [target["code"], *other_codes(target)]}
        for a in suggestion["aliases"]:
            if compact(a) in known:
                found.append(("problem_alias_known", {"alias": a}))
            elif owner := find_owner(a, societies, exclude=target["code"]):
                found.append(("problem_alias_taken", {"alias": a, "code": owner["code"]}))
    elif kind == "correction":
        new_code = suggestion["changes"].get("code")
        if new_code and (owner := code_owner(new_code, societies, exclude=target["code"])):
            found.append(("problem_code_taken", {"code": new_code, "owner": owner["code"]}))
    elif kind == "verify" and target["verified"]:
        found.append(("problem_already_verified", {}))
    elif kind == "new_society":
        code = suggestion["society"]["code"]
        if owner := code_owner(code, societies):
            found.append(("problem_code_taken", {"code": code, "owner": owner["code"]}))
    return found


# --- Reviewing suggestions --------------------------------------------------------------------------

def _claim(suggestion_id: ObjectId, status: str, user: str, note: str) -> bool:
    """Mark a pending suggestion as reviewed. False if another admin got there first."""
    result = get_db()["suggestions"].update_one(
        {"_id": suggestion_id, "status": "pending"},
        {"$set": {"status": status, "reviewed_by": user, "reviewed_at": _now(), "review_note": note}})
    return result.modified_count == 1


def _unclaim(suggestion_id: ObjectId):
    get_db()["suggestions"].update_one(
        {"_id": suggestion_id},
        {"$set": {"status": "pending"}, "$unset": {"reviewed_by": "", "reviewed_at": "", "review_note": ""}})


def approve(suggestion: dict, user: str, note: str = "") -> Problem:
    if found := problems(suggestion, all_societies()):
        return found[0]
    if not _claim(suggestion["_id"], "approved", user, note):
        return "problem_already_reviewed", {}

    societies, kind = get_db()["societies"], suggestion["kind"]
    try:
        if kind == "alias":
            result = societies.update_one({"code": suggestion["target_code"]},
                                          {"$addToSet": {"aliases": {"$each": suggestion["aliases"]}}})
        elif kind == "correction":
            changes = suggestion["changes"]
            result = societies.update_one({"code": suggestion["target_code"]}, {"$set": changes}) if changes else None
        elif kind == "verify":
            result = societies.update_one({"code": suggestion["target_code"]},
                                          {"$set": {"verified": True, "verified_at": _now()}})
        elif kind == "new_society":
            result = None
            societies.insert_one({**suggestion["society"], "verified": False, "added_at": _now()})
        else:
            raise ValueError(f"Unknown suggestion kind {kind!r}")
        if result is not None and result.matched_count == 0:
            raise LookupError(suggestion.get("target_code"))
    except DuplicateKeyError:
        _unclaim(suggestion["_id"])
        return "problem_code_taken", {"code": suggestion.get("changes", {}).get("code")
                                      or suggestion.get("society", {}).get("code"), "owner": "?"}
    except LookupError:
        _unclaim(suggestion["_id"])
        return "problem_target_gone", {"code": suggestion.get("target_code")}
    refresh_societies()
    return None


def reject(suggestion: dict, user: str, note: str = "") -> Problem:
    return None if _claim(suggestion["_id"], "rejected", user, note) else ("problem_already_reviewed", {})


# --- Direct edits -----------------------------------------------------------------------------------

def validate_record(record: dict, societies: list[dict], original_code: str = "") -> list[tuple[str, dict]]:
    found = []
    missing = [f for f, v in [("field_code", record["code"]), ("field_society_name", record["society"]["name"]),
                              ("field_type", record["type"] in TYPES)] if not v]
    if missing:
        found.append(("err_required_keys", {"fields": missing}))
    if record["code"] and (owner := code_owner(record["code"], societies, exclude=original_code)):
        found.append(("problem_code_taken", {"code": record["code"], "owner": owner["code"]}))
    for a in record.get("aliases", []):
        if owner := code_owner(a, societies, exclude=original_code):
            found.append(("problem_alias_taken", {"alias": a, "code": owner["code"]}))
    return found


def save_society(record: dict, user: str, original_code: str = "") -> Problem:
    """Create (no original_code) or replace a society. `record` holds the editable fields only."""
    societies = get_db()["societies"]
    try:
        if original_code:
            before = societies.find_one({"code": original_code}, {"_id": 0})
            if not before:
                return "problem_target_gone", {"code": original_code}
            after = {**before, **record}
            if record.get("verified") and not before.get("verified"):
                after["verified_at"] = _now()
            societies.replace_one({"code": original_code}, after)
            _audit(user, "edit", record["code"], before, after)
        else:
            after = {**record, "added_at": _now()}
            societies.insert_one(dict(after))
            _audit(user, "create", record["code"], None, after)
    except DuplicateKeyError:
        return "problem_code_taken", {"code": record["code"], "owner": "?"}
    refresh_societies()
    return None


def delete_society(code: str, user: str) -> Problem:
    societies = get_db()["societies"]
    before = societies.find_one({"code": code}, {"_id": 0})
    if not before:
        return "problem_target_gone", {"code": code}
    societies.delete_one({"code": code})
    _audit(user, "delete", code, before, None)
    refresh_societies()
    return None
