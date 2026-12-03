import json
from datetime import datetime, timezone

import streamlit as st

from unisdb import admin_ops
from unisdb.auth import logout, require_admin
from unisdb.i18n import t
from unisdb.records import TYPES, institutions_csv, other_codes, split_aliases
from unisdb.text import clean
from unisdb.ui import md_escape

user = require_admin()
state = st.session_state
state.setdefault("admin_nonce", 0)

KINDS = ["alias", "correction", "verify", "new_society"]
FIELD_LABELS = {
    "code": "field_code", "country": "field_country", "type": "field_type", "decentralized": "field_decentralized",
    "society.name": "field_society_name", "society.acronym": "field_society_acronym",
    "institution.name": "field_institution_name", "institution.acronym": "field_institution_acronym",
}
NEW = "__new__"

with st.sidebar:
    st.caption(t("admin_logged_in_as", user=user))
    if st.button(t("admin_logout"), icon=":material/logout:"):
        logout()
        st.rerun()

try:
    societies = admin_ops.all_societies()
    pending = admin_ops.pending_suggestions()
except Exception:
    st.error(t("db_error"))
    st.stop()
by_code = {s["code"]: s for s in societies}
countries = sorted({s["country"] for s in societies if s["country"]})


def fmt_dt(value) -> str:
    if not isinstance(value, datetime):
        return ""
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")


def society_label(code: str) -> str:
    s = by_code.get(code)
    return f"{s['society']['name']} ({code})" if s else f"{code} ({t('admin_missing')})"


def problem_text(problem: tuple[str, dict]) -> str:
    key, kwargs = problem
    if key == "err_required_keys":
        return t("err_required", fields=", ".join(t(f) for f in kwargs["fields"]))
    return t(key, **kwargs)


def flash(kind: str, text: str):
    state.admin_flash = (kind, text)


def show_value(field: str, value) -> str:
    if field == "decentralized":
        return t("yes") if value else t("no")
    if field == "type" and value in TYPES:
        return t(f"type_{value}")
    return md_escape(str(value)) if value else "—"


def get_path(society: dict, field: str):
    value = society
    for part in field.split("."):
        value = value.get(part, "") if isinstance(value, dict) else ""
    return value


# --- Pending suggestions ----------------------------------------------------------------------------

def suggestion_body(sg: dict):
    kind = sg["kind"]
    target = by_code.get(sg.get("target_code", ""))
    if kind == "alias":
        st.markdown(f"{t('admin_new_codes')}: " + " ".join(f":green-badge[{md_escape(a)}]" for a in sg["aliases"]))
        if target:
            st.caption(f"{t('current_codes')}: " + ", ".join([target["code"], *other_codes(target)]))
    elif kind == "correction":
        lines = []
        for field, new in sg["changes"].items():
            old = get_path(target, field) if target else ""
            lines.append(f"- {t(FIELD_LABELS.get(field, field))}: ~~{show_value(field, old)}~~ → "
                         f"**{show_value(field, new)}**")
        st.markdown("\n".join(lines) or t("admin_no_field_changes"))
    elif kind == "verify":
        st.markdown(f"{t('verify_position')}: **{md_escape(sg.get('position', ''))}**")
        if target:
            st.caption(" · ".join(filter(None, [target["institution"]["name"], target["country"],
                                                t(f"type_{target['type']}")])))
    elif kind == "new_society":
        rec = sg["society"]
        rows = [("field_code", rec["code"]), ("field_society_acronym", rec["society"]["acronym"]),
                ("field_institution_name", rec["institution"]["name"]),
                ("field_institution_acronym", rec["institution"]["acronym"]),
                ("field_country", rec["country"]), ("field_type", t(f"type_{rec['type']}")),
                # DECENTRALIZED (hidden until the criteria are clear):
                # ("field_decentralized", t("yes") if rec.get("decentralized") else t("no")),
                ("field_aliases", ", ".join(rec.get("aliases", [])))]
        st.markdown("\n".join(f"- {t(k)}: {md_escape(v) if v else '—'}" for k, v in rows))

    if sg.get("note"):
        st.markdown(f"**{t('field_note')}:** {md_escape(sg['note'])}")
    contact = sg.get("contact") or {}
    if any(contact.values()):
        parts = [contact.get("name"), contact.get("email"), contact.get("phone")]
        st.caption(f"{t('admin_contact')}: " + " · ".join(md_escape(p) for p in parts if p))


def suggestion_card(sg: dict):
    sid = str(sg["_id"])
    title = (f"{sg['society']['society']['name']} ({sg['society']['code']})" if sg["kind"] == "new_society"
             else society_label(sg.get("target_code", "")))
    with st.container(border=True):
        st.markdown(f":violet-badge[{t('kind_' + sg['kind'])}] **{md_escape(title)}**")
        st.caption(fmt_dt(sg.get("created_at")))
        suggestion_body(sg)

        found = admin_ops.problems(sg, societies)
        for p in found:
            st.warning(problem_text(p), icon=":material/warning:")

        note = st.text_input(t("admin_review_note"), key=f"review_note_{sid}", placeholder=t("admin_review_note_hint"))
        approve_col, reject_col = st.columns(2)
        if approve_col.button(t("admin_approve"), key=f"approve_{sid}", type="primary", icon=":material/check:",
                              disabled=bool(found), width="stretch"):
            if problem := admin_ops.approve(sg, user, clean(note)):
                flash("error", problem_text(problem))
            else:
                flash("success", t("admin_approved", title=title))
            st.rerun()
        if reject_col.button(t("admin_reject"), key=f"reject_{sid}", icon=":material/close:", width="stretch"):
            if problem := admin_ops.reject(sg, user, clean(note)):
                flash("error", problem_text(problem))
            else:
                flash("success", t("admin_rejected", title=title))
            st.rerun()


# --- Society editor ---------------------------------------------------------------------------------

def society_editor():
    if "admin_select_next" in state:  # set after saving/deleting; must be applied before the selectbox exists
        state.admin_select = state.pop("admin_select_next")
    options = [NEW, *sorted(by_code, key=lambda c: by_code[c]["society"]["name"].lower())]
    if state.get("admin_select") not in options:
        state.admin_select = NEW
    choice = st.selectbox(t("target_society"), options, key="admin_select",
                          format_func=lambda c: t("admin_new_society") if c == NEW else society_label(c))
    current = by_code.get(choice)
    blank = {"code": "", "country": "", "type": "universidad", "verified": False, "aliases": [],  # DECENTRALIZED: add "decentralized": False
             "society": {"name": "", "acronym": ""}, "institution": {"name": "", "acronym": ""}}
    rec = current or blank

    with st.form(f"edit_{choice}_{state.admin_nonce}"):
        left, right = st.columns(2)
        code = left.text_input(t("field_code") + " *", value=rec["code"])
        country_options = countries if not rec["country"] or rec["country"] in countries else [*countries, rec["country"]]
        country = right.selectbox(t("field_country"), country_options, accept_new_options=True,
                                  index=country_options.index(rec["country"]) if rec["country"] else None)
        society_name = left.text_input(t("field_society_name") + " *", value=rec["society"]["name"])
        society_acronym = right.text_input(t("field_society_acronym"), value=rec["society"]["acronym"])
        institution_name = left.text_input(t("field_institution_name"), value=rec["institution"]["name"])
        institution_acronym = right.text_input(t("field_institution_acronym"), value=rec["institution"]["acronym"])
        kind_of = left.selectbox(t("field_type") + " *", TYPES, index=TYPES.index(rec["type"]),
                                 format_func=lambda x: t(f"type_{x}"))
        aliases = right.text_input(t("field_aliases"), value=", ".join(rec.get("aliases", [])),
                                   help=t("new_aliases_help"))
        verified = st.checkbox(t("verified"), value=rec["verified"])
        # DECENTRALIZED (hidden until the criteria are clear): swap in these lines instead of the one above.
        # flag_left, flag_right = st.columns(2)
        # decentralized = flag_left.checkbox(t("field_decentralized"), value=bool(rec.get("decentralized")),
        #                                    help=t("field_decentralized_help"))
        # verified = flag_right.checkbox(t("verified"), value=rec["verified"])
        saved = st.form_submit_button(t("admin_save"), type="primary", icon=":material/save:")

    if saved:
        record = {
            "code": clean(code), "country": clean(country or ""), "type": kind_of, "verified": verified,
            # DECENTRALIZED (hidden until the criteria are clear):
            # "decentralized": decentralized,
            "society": {"name": clean(society_name), "acronym": clean(society_acronym)},
            "institution": {"name": clean(institution_name), "acronym": clean(institution_acronym)},
            "aliases": split_aliases(aliases),
        }
        original = choice if current else ""
        found = admin_ops.validate_record(record, societies, original_code=original)
        if found:
            for p in found:
                st.error(problem_text(p))
        elif problem := admin_ops.save_society(record, user, original_code=original):
            st.error(problem_text(problem))
        else:
            flash("success", t("admin_saved", code=record["code"]))
            state.admin_select_next = record["code"]
            state.admin_nonce += 1
            st.rerun()

    if current:
        with st.expander(t("admin_delete_heading"), icon=":material/delete:"):
            st.caption(t("admin_delete_hint", code=choice))
            typed = st.text_input(t("admin_delete_confirm"), key=f"delete_confirm_{choice}")
            if st.button(t("admin_delete"), type="primary", disabled=typed.strip() != choice, key=f"delete_{choice}"):
                if problem := admin_ops.delete_society(choice, user):
                    flash("error", problem_text(problem))
                else:
                    flash("success", t("admin_deleted", code=choice))
                    state.admin_select_next = NEW
                st.rerun()

    st.divider()
    backup = json.dumps(sorted(societies, key=lambda s: s["code"]), ensure_ascii=False, indent=2, default=str)
    buttons = st.container(horizontal=True)
    buttons.download_button(t("admin_backup"), backup, file_name=f"societies-{datetime.now():%Y%m%d}.json",
                            mime="application/json", icon=":material/download:")
    buttons.download_button(t("download_csv"), institutions_csv(societies), help=t("download_csv_help"),
                            file_name=f"institutions-{datetime.now():%Y%m%d}.csv", mime="text/csv; charset=utf-8",
                            icon=":material/table_view:")


# --- History ----------------------------------------------------------------------------------------

def history():
    st.subheader(t("admin_reviewed_heading"))
    reviewed = admin_ops.reviewed_suggestions()
    if reviewed:
        st.dataframe([{
            t("admin_col_reviewed_at"): fmt_dt(sg.get("reviewed_at")),
            t("admin_col_kind"): t("kind_" + sg["kind"]),
            t("target_society"): sg["society"]["code"] if sg["kind"] == "new_society" else sg.get("target_code", ""),
            t("admin_col_status"): t("admin_status_" + sg["status"]),
            t("admin_col_by"): sg.get("reviewed_by", ""),
            t("admin_review_note"): sg.get("review_note", ""),
            t("admin_contact"): (sg.get("contact") or {}).get("email", ""),
        } for sg in reviewed], hide_index=True)
    else:
        st.caption(t("admin_nothing_yet"))

    st.subheader(t("admin_audit_heading"))
    entries = admin_ops.audit_entries()
    if entries:
        st.dataframe([{
            t("admin_col_at"): fmt_dt(e["at"]),
            t("admin_col_by"): e["user"],
            t("admin_col_action"): t("admin_action_" + e["action"]),
            t("field_code"): e["code"],
        } for e in entries], hide_index=True)
    else:
        st.caption(t("admin_nothing_yet"))


# --- Page -------------------------------------------------------------------------------------------

st.title(t("nav_admin"))
if flashed := state.pop("admin_flash", None):
    kind, text = flashed
    (st.success if kind == "success" else st.error)(text)

pending_tab, societies_tab, history_tab = st.tabs([
    t("admin_tab_pending", count=len(pending)), t("admin_tab_societies"), t("admin_tab_history")])

with pending_tab:
    if not pending:
        st.info(t("admin_no_pending"), icon=":material/inbox:")
    else:
        kinds = st.pills(t("filter_type"), KINDS, selection_mode="multi", key="admin_kind_filter",
                         format_func=lambda k: f"{t('kind_' + k)} ({sum(sg['kind'] == k for sg in pending)})")
        for sg in pending:
            if not kinds or sg["kind"] in kinds:
                suggestion_card(sg)

with societies_tab:
    society_editor()

with history_tab:
    history()
