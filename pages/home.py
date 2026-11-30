import streamlit as st

from unisdb.i18n import t
from unisdb.search import search
from unisdb.text import normalize
from unisdb.ui import add_info_footer, society_card, societies_or_stop

TYPES = ["universidad", "escolar", "independiente"]
RESULT_LIMIT = 30

societies = societies_or_stop()
countries = sorted({s["country"] for s in societies if s["country"]})

st.title(t("app_title"))
st.caption(t("loaded_summary", societies=len(societies), countries=len(countries)))

# Keep the query in the URL so a search can be shared as a link.
if "query" not in st.session_state:
    st.session_state.query = st.query_params.get("q", "")
query = st.text_input(t("search_label"), key="query", placeholder=t("search_placeholder"),
                      icon=":material/search:", label_visibility="collapsed")
if query.strip():
    st.query_params["q"] = query.strip()
else:
    st.query_params.pop("q", None)

left, middle, right = st.columns([2, 2, 1], vertical_alignment="bottom")
country_filter = left.multiselect(t("filter_country"), countries)
type_filter = middle.pills(t("filter_type"), TYPES, selection_mode="multi", format_func=lambda x: t(f"type_{x}"))
verified_only = right.toggle(t("filter_verified"))

pool = [s for s in societies
        if (not country_filter or s["country"] in country_filter)
        and (not type_filter or s["type"] in type_filter)
        and (not verified_only or s["verified"])]

if query.strip():
    matches = search(query, pool, limit=RESULT_LIMIT)
    st.caption(t("results_count_one") if len(matches) == 1 else t("results_count", count=len(matches)))
    if not matches:
        st.info(t("no_results", query=query.strip()), icon=":material/search_off:")
    for m in matches:
        society_card(m.society, matched=m.matched)
else:
    st.caption(t("showing_all", count=len(pool)))
    for s in sorted(pool, key=lambda s: normalize(s["society"]["name"])):
        society_card(s)

add_info_footer()
