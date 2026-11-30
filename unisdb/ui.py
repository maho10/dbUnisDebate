import streamlit as st

from unisdb.data import load_societies
from unisdb.i18n import t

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

def _badge_text(text: str) -> str:
    # Square brackets would close the badge directive early.
    return text.replace("[", "(").replace("]", ")")


def society_card(society: dict, matched: str = ""):
    name, institution = society["society"]["name"], society["institution"]["name"]
    with st.container(border=True):
        st.markdown(f"**{name}**")
        details = [institution] if institution and institution != name else []
        details.append(society["country"] or t("no_country"))
        st.caption(" · ".join(details))

        badges = [f":blue-badge[{_badge_text(society['code'])}]",
                  f":gray-badge[{t('type_' + society['type'])}]"]
        if society["verified"]:
            badges.append(f":green-badge[:material/verified: {t('verified')}]")
        st.markdown(" ".join(badges))

        if matched and matched not in (society["code"], name, institution):
            st.caption(t("matched_on", value=matched))
