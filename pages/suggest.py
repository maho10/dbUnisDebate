import re

import streamlit as st
from rapidfuzz import fuzz

from unisdb.data import add_suggestion
from unisdb.i18n import t
from unisdb.records import TYPES, find_owner, other_codes, split_aliases
from unisdb.text import clean, compact, normalize
from unisdb.ui import societies_or_stop

KINDS = ["alias", "correction", "verify", "new_society"]
MAX_PER_SESSION = 10
SIMILAR_SCORE = 90
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Correction form fields: (path in the society document, label key).
FIELDS = [
    (("society", "name"), "field_society_name"),
    (("society", "acronym"), "field_society_acronym"),
    (("institution", "name"), "field_institution_name"),
    (("institution", "acronym"), "field_institution_acronym"),
]

societies = societies_or_stop()
by_code = {s["code"]: s for s in societies}
countries = sorted({s["country"] for s in societies if s["country"]})
state = st.session_state
state.setdefault("suggestions_sent", 0)
state.setdefault("suggest_nonce", 0)  # bumped after a successful send to give every form field a fresh, empty key


def label_of(code: str) -> str:
    return f"{by_code[code]['society']['name']} ({code})"


def owner_of(code: str, exclude: str = "") -> dict | None:
    return find_owner(code, societies, exclude)


def similar_societies(name: str, limit: int = 3) -> list[str]:
    # Full-name comparison on purpose: search() drops words like "universidad"/"debate",
    # which would flag every Chilean society as a duplicate of "...Universidad de Chile".
    q = normalize(name)
    scored = [(max(fuzz.token_sort_ratio(q, normalize(n)) for n in (s["society"]["name"], s["institution"]["name"]) if n),
               s["code"]) for s in societies]
    return [code for score, code in sorted(scored, reverse=True)[:limit] if score >= SIMILAR_SCORE]


def contact_fields(nonce: int) -> dict:
    with st.expander(t("contact_heading")):
        st.caption(t("contact_help"))
        left, right = st.columns(2)
        name = left.text_input(t("contact_name"), key=f"contact_name_{nonce}")
        email = right.text_input(t("contact_email"), key=f"contact_email_{nonce}")
    return {"name": clean(name), "email": clean(email)}


def society_summary(society: dict):
    with st.container(border=True):
        st.markdown(f"**{society['society']['name']}** · :blue-background[{society['code']}]")
        rows = [
            (t("field_society_acronym"), society["society"]["acronym"]),
            (t("field_institution_name"), society["institution"]["name"]),
            (t("field_institution_acronym"), society["institution"]["acronym"]),
            (t("field_country"), society["country"]),
            (t("field_type"), t(f"type_{society['type']}")),
            # DECENTRALIZED (hidden until the criteria are clear):
            # (t("field_decentralized"), t("yes") if society.get("decentralized") else t("no")),
            (t("other_codes"), ", ".join(other_codes(society))),
        ]
        st.markdown("\n".join(f"- {label}: {value or '—'}" for label, value in rows))


def submit(suggestion: dict, errors: list[str], contact: dict):
    if contact["email"] and not EMAIL_RE.match(contact["email"]):
        errors.append(t("err_bad_email"))
    if errors:
        for e in errors:
            st.error(e, icon=":material/error:")
        return
    try:
        add_suggestion({**suggestion, "contact": contact, "lang": state.get("lang", "es")})
    except Exception:
        st.error(t("send_error"))
        return
    state.suggestions_sent += 1
    state.suggest_nonce += 1
    state.suggest_flash = True
    st.rerun()


st.title(t("nav_suggest"))
st.caption(t("suggest_intro"))

if state.pop("suggest_flash", False):
    st.success(t("sent_ok"), icon=":material/check_circle:")

if state.suggestions_sent >= MAX_PER_SESSION:
    st.warning(t("too_many"))
    st.stop()

# Arriving from a society row on the home page: ?code=XYZ (and optionally &kind=verify) preselects it.
unverified = sorted((c for c, s in by_code.items() if not s["verified"]), key=lambda c: by_code[c]["society"]["name"].lower())
code_param, kind_param = st.query_params.get("code"), st.query_params.get("kind")
if code_param in by_code and "suggest_target" not in state and "verify_target" not in state:
    if kind_param == "verify" and code_param in unverified:
        state.verify_target, state.suggest_kind = code_param, "verify"
    else:
        state.suggest_target, state.suggest_kind = code_param, "alias"
state.setdefault("suggest_kind", "alias")

kind = st.segmented_control(t("suggest_kind"), KINDS, key="suggest_kind", required=True,
                            format_func=lambda k: t(f"kind_{k}"))
nonce = state.suggest_nonce

if kind in ("alias", "correction"):
    target = st.selectbox(t("target_society"), sorted(by_code, key=lambda c: by_code[c]["society"]["name"].lower()),
                          index=None, key="suggest_target", format_func=label_of,
                          placeholder=t("target_placeholder"))
    if target:
        st.query_params["code"] = target
    else:
        st.query_params.pop("code", None)
    society = by_code.get(target)
    if society:
        codes = [society["code"], *other_codes(society)]
        st.markdown(f"{t('current_codes')}: " + " ".join(f":blue-badge[{c}]" for c in codes))

if kind == "alias":
    with st.form(f"alias_form_{nonce}"):
        aliases_text = st.text_input(t("new_aliases"), help=t("new_aliases_help"))
        note = st.text_area(t("field_note"), help=t("field_note_help"), height=80)
        contact = contact_fields(nonce)
        sent = st.form_submit_button(t("submit"), type="primary", icon=":material/send:")
    if sent:
        errors, aliases = [], split_aliases(aliases_text)
        if not society:
            errors.append(t("err_pick_society"))
        elif not aliases:
            errors.append(t("err_no_aliases"))
        else:
            known = {compact(c) for c in [society["code"], society["society"]["name"], *other_codes(society)]}
            for a in aliases:
                if compact(a) in known:
                    errors.append(t("err_alias_known", alias=a))
                elif other := owner_of(a, exclude=society["code"]):
                    errors.append(t("err_alias_taken", alias=a, society=label_of(other["code"])))
        submit({"kind": "alias", "target_code": target, "aliases": aliases, "note": clean(note)}, errors, contact)

elif kind == "correction":
    if society:
        with st.form(f"correction_form_{target}_{nonce}"):
            code = st.text_input(t("field_code"), value=society["code"], help=t("field_code_help"))
            left, right = st.columns(2)
            values = {}
            for i, (path, label) in enumerate(FIELDS):
                col = left if i % 2 == 0 else right
                values[path] = col.text_input(t(label), value=society[path[0]][path[1]])
            country_options = countries if society["country"] in countries or not society["country"] else [*countries, society["country"]]
            country = left.selectbox(t("field_country"), country_options, accept_new_options=True,
                                     index=country_options.index(society["country"]) if society["country"] else None)
            kind_of = right.selectbox(t("field_type"), TYPES, index=TYPES.index(society["type"]),
                                      format_func=lambda x: t(f"type_{x}"))
            # DECENTRALIZED (hidden until the criteria are clear):
            # decentralized = st.checkbox(t("field_decentralized"), value=bool(society.get("decentralized")),
            #                             help=t("field_decentralized_help"))
            note = st.text_area(t("field_note"), help=t("field_note_help"), height=80)
            contact = contact_fields(nonce)
            sent = st.form_submit_button(t("submit"), type="primary", icon=":material/send:")
        if sent:
            errors, changes = [], {}
            new_code = clean(code)
            if not new_code:
                errors.append(t("err_required", fields=t("field_code")))
            elif new_code != society["code"]:
                if other := owner_of(new_code, exclude=society["code"]):
                    errors.append(t("err_code_taken", code=new_code, society=label_of(other["code"])))
                changes["code"] = new_code
            for path, _ in FIELDS:
                if clean(values[path]) != society[path[0]][path[1]]:
                    changes[".".join(path)] = clean(values[path])
            if clean(country or "") != society["country"]:
                changes["country"] = clean(country or "")
            if kind_of != society["type"]:
                changes["type"] = kind_of
            # DECENTRALIZED (hidden until the criteria are clear):
            # if decentralized != bool(society.get("decentralized")):
            #     changes["decentralized"] = decentralized
            if not changes and not clean(note):
                errors.append(t("err_no_changes"))
            submit({"kind": "correction", "target_code": target, "changes": changes, "note": clean(note)},
                   errors, contact)

elif kind == "verify":
    st.caption(t("verify_intro"))
    target = st.selectbox(t("target_society"), unverified, index=None, key="verify_target",
                          format_func=label_of, placeholder=t("target_placeholder"))
    if target:
        st.query_params.update({"code": target, "kind": "verify"})
    else:
        st.query_params.pop("code", None)
    society = by_code.get(target)
    if society:
        society_summary(society)
        st.caption(t("verify_wrong_info"))
        with st.form(f"verify_form_{target}_{nonce}"):
            position = st.text_input(t("verify_position") + " *", help=t("verify_position_help"))
            left, right = st.columns(2)
            name = left.text_input(t("contact_name") + " *")
            email = right.text_input(t("contact_email") + " *")
            phone = left.text_input(t("contact_phone"))
            note = st.text_area(t("field_note"), height=80)
            confirm = st.checkbox(t("verify_confirm"))
            sent = st.form_submit_button(t("verify_submit"), type="primary", icon=":material/verified:")
        if sent:
            contact = {"name": clean(name), "email": clean(email), "phone": clean(phone)}
            errors = []
            missing = [t(k) for k, v in [("verify_position", clean(position)), ("contact_name", contact["name"]),
                                         ("contact_email", contact["email"])] if not v]
            if missing:
                errors.append(t("err_required", fields=", ".join(missing)))
            if not confirm:
                errors.append(t("err_verify_confirm"))
            submit({"kind": "verify", "target_code": target, "position": clean(position), "confirmed": confirm,
                    "note": clean(note)}, errors, contact)

else:  # new_society
    with st.form(f"new_society_form_{nonce}"):
        left, right = st.columns(2)
        society_name = left.text_input(t("field_society_name") + " *")
        society_acronym = right.text_input(t("field_society_acronym"))
        institution_name = left.text_input(t("field_institution_name"))
        institution_acronym = right.text_input(t("field_institution_acronym"))
        code = left.text_input(t("field_code") + " *", help=t("field_code_help"))
        country = right.selectbox(t("field_country") + " *", countries, index=None, accept_new_options=True)
        kind_of = left.selectbox(t("field_type") + " *", TYPES, index=None, format_func=lambda x: t(f"type_{x}"))
        aliases_text = right.text_input(t("field_aliases"), help=t("new_aliases_help"))
        # DECENTRALIZED (hidden until the criteria are clear):
        # decentralized = st.checkbox(t("field_decentralized"), help=t("field_decentralized_help"))
        note = st.text_area(t("field_note"), help=t("field_note_help"), height=80)
        confirm = st.checkbox(t("confirm_distinct"))
        contact = contact_fields(nonce)
        sent = st.form_submit_button(t("submit"), type="primary", icon=":material/send:")
    if sent:
        errors = []
        society_name, code, country = clean(society_name), clean(code), clean(country or "")
        missing = [t(k) for k, v in [("field_society_name", society_name), ("field_code", code),
                                     ("field_country", country), ("field_type", kind_of)] if not v]
        if missing:
            errors.append(t("err_required", fields=", ".join(missing)))
        if code and (other := owner_of(code)):
            errors.append(t("err_code_taken", code=code, society=label_of(other["code"])))
        if society_name and not confirm:
            similar = similar_societies(society_name)
            if similar:
                errors.append(t("err_similar", societies=", ".join(label_of(c) for c in similar)))
        record = {
            "code": code,
            "country": country,
            "type": kind_of,
            # DECENTRALIZED (hidden until the criteria are clear):
            # "decentralized": decentralized,
            "institution": {"name": clean(institution_name), "acronym": clean(institution_acronym)},
            "society": {"name": society_name, "acronym": clean(society_acronym)},
            "aliases": split_aliases(aliases_text),
        }
        submit({"kind": "new_society", "society": record, "note": clean(note)}, errors, contact)
