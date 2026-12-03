from collections import Counter

import streamlit as st

from unisdb.i18n import t
from unisdb.records import TYPES, institutions_csv
from unisdb.search import search
from unisdb.text import normalize
from unisdb.ui import add_info_footer, country_label, societies_or_stop, society_row

RESULT_LIMIT = 30
CARDS_PER_ROW = 6

societies = societies_or_stop()
country_counts = Counter(s["country"] for s in societies if s["country"])

st.title(t("app_title"))
st.caption(t("loaded_summary", societies=len(societies), countries=len(country_counts)))

# Keep the query in the URL so a search can be shared as a link.
if "query" not in st.session_state:
    st.session_state.query = st.query_params.get("q", "")
query = st.text_input(t("search_label"), key="query", placeholder=t("search_placeholder"),
                      icon=":material/search:", label_visibility="collapsed")
if query.strip():
    st.query_params["q"] = query.strip()
else:
    st.query_params.pop("q", None)

# Country cards double as the country filter: click to select, click again to clear.
if "selected_countries" not in st.session_state:
    st.session_state.selected_countries = set()


def toggle_country(country: str):
    st.session_state.selected_countries ^= {country}


st.subheader(t("countries_heading"))
by_count = sorted(country_counts.items(), key=lambda kv: (-kv[1], normalize(kv[0])))
for start in range(0, len(by_count), CARDS_PER_ROW):
    for col, (country, count) in zip(st.columns(CARDS_PER_ROW), by_count[start:start + CARDS_PER_ROW]):
        selected = country in st.session_state.selected_countries
        col.button(country_label(country, count), key=f"country_{country}", width="stretch",
                   type="primary" if selected else "secondary", on_click=toggle_country, args=(country,))

st.subheader(t("societies_heading"))
left, right = st.columns([4, 1], vertical_alignment="bottom")
type_filter = left.pills(t("filter_type"), TYPES, selection_mode="multi", format_func=lambda x: t(f"type_{x}"))
verified_only = right.toggle(t("filter_verified"))
# DECENTRALIZED (hidden until the criteria are clear): swap in these lines instead of the three above.
# left, middle, right = st.columns([3, 1, 1], vertical_alignment="bottom")
# type_filter = left.pills(t("filter_type"), TYPES, selection_mode="multi", format_func=lambda x: t(f"type_{x}"))
# decentralized_only = middle.toggle(t("filter_decentralized"))
# verified_only = right.toggle(t("filter_verified"))

selected_countries = st.session_state.selected_countries
pool = [s for s in societies
        if (not selected_countries or s["country"] in selected_countries)
        and (not type_filter or s["type"] in type_filter)
        # DECENTRALIZED (hidden until the criteria are clear):
        # and (not decentralized_only or s.get("decentralized"))
        and (not verified_only or s["verified"])]

if query.strip():
    matches = search(query, pool, limit=RESULT_LIMIT)
    st.caption(t("results_count_one") if len(matches) == 1 else t("results_count", count=len(matches)))
    if not matches:
        st.info(t("no_results", query=query.strip()), icon=":material/search_off:")
    for m in matches:
        society_row(m.society, matched=m.matched)
else:
    st.caption(t("showing_all", count=len(pool)))
    for s in sorted(pool, key=lambda s: normalize(s["society"]["name"])):
        society_row(s)

# Exports exactly what is listed above (search and filters applied).
listed = [m.society for m in matches] if query.strip() else pool
if listed:
    st.download_button(t("download_csv"), institutions_csv(listed), file_name="institutions.csv", mime="text/csv; charset=utf-8",
                       help=t("download_csv_help"), icon=":material/download:")

add_info_footer()
