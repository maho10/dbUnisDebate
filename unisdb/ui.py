import streamlit as st

from unisdb.countries import flag_url
from unisdb.data import load_societies
from unisdb.i18n import t
from unisdb.records import other_codes
from unisdb.text import compact

SUGGEST_PAGE = "pages/suggest.py"


def societies_or_stop() -> list[dict]:
    try:
        return load_societies()
    except Exception:
        st.error(t("db_error"))
        st.stop()


def add_info_footer():
    st.divider()
    left, right = st.columns([3, 1], vertical_alignment="center")
    left.caption(t("add_info_hint"))
    if right.button(t("add_info"), icon=":material/add:", width="stretch"):
        st.switch_page(SUGGEST_PAGE)


_MD_SPECIAL = set("\\`*_{}[]()#+-.!|~<>$:")


def md_escape(text: str) -> str:
    """Show user-typed text literally in st.markdown: no links, images, formatting or :color[] directives."""
    return "".join(f"\\{c}" if c in _MD_SPECIAL else c for c in str(text))


def _escape(text: str) -> str:
    # Square brackets would close a :color[...] directive early.
    return text.replace("[", "(").replace("]", ")")


def country_label(country: str, count: int) -> str:
    url = flag_url(country)
    flag = f"![]({url}) " if url else ":material/public: "
    return f"{flag}{country} · {count}"


def society_row(society: dict, matched: str = ""):
    name, institution = society["society"]["name"], society["institution"]["name"]
    parts = [f"**{name}**", f":blue-background[{_escape(society['code'])}]", f":gray[{t('type_' + society['type'])}]"]
    # DECENTRALIZED (hidden until the criteria are clear):
    # if society.get("decentralized"):
    #     parts.append(f":orange[:material/hub: {t('decentralized')}]")
    if society["verified"]:
        parts.append(f":green[:material/verified: {t('verified')}]")

    with st.expander(" · ".join(parts), key=f"society_{society['code']}"):
        details = [institution] if institution and institution != name else []
        details.append(society["country"] or t("no_country"))
        st.caption(" · ".join(details))

        codes = other_codes(society)
        if codes:
            st.markdown(f"{t('other_codes')}: " + " ".join(f":blue-badge[{_escape(c)}]" for c in codes))
        else:
            st.caption(t("no_other_codes"))

        shown = {compact(v) for v in (society["code"], name, institution, *codes)}
        if matched and compact(matched) not in shown:
            st.caption(t("matched_on", value=matched))

        lang = st.session_state.get("lang", "es")
        links = st.container(horizontal=True)
        links.page_link(SUGGEST_PAGE, label=t("suggest_for_society"), icon=":material/edit:",
                        query_params={"code": society["code"], "lang": lang})
        if not society["verified"]:
            links.page_link(SUGGEST_PAGE, label=t("verify_for_society"), icon=":material/verified:",
                            query_params={"code": society["code"], "kind": "verify", "lang": lang})
