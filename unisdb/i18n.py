import streamlit as st

LANGUAGES = {"es": "Español", "en": "English"}
DEFAULT_LANG = "es"

STRINGS = {
    "es": {
        "app_title": "Instituciones de Debate",
        "nav_home": "Inicio",
        "nav_suggest": "Agregar información",
        "nav_admin": "Administración",
        "language": "Idioma",
        "add_info": "Agregar información",
        "add_info_hint": "¿Falta una sociedad, un código o un nombre alternativo?",
        "loaded_summary": "{societies} sociedades en {countries} países",
        "db_error": "No se pudo conectar a la base de datos. Intenta de nuevo en unos minutos.",
        "coming_soon": "Próximamente.",
        "search_label": "Buscar",
        "search_placeholder": "Código, siglas, sociedad o institución (ej. UNAM, Complutense, SODEUCH)",
        "filter_country": "País",
        "filter_type": "Tipo",
        "filter_verified": "Solo verificadas",
        "type_universidad": "Universidad",
        "type_escolar": "Escolar",
        "type_independiente": "Independiente",
        "verified": "Verificada",
        "no_country": "Sin país",
        "matched_on": "Coincide con: {value}",
        "results_count": "{count} resultados",
        "results_count_one": "1 resultado",
        "showing_all": "{count} sociedades",
        "no_results": "No encontramos nada para «{query}». Revisa la ortografía o prueba con las siglas.",
    },
    "en": {
        "app_title": "Debate Institutions",
        "nav_home": "Home",
        "nav_suggest": "Add information",
        "nav_admin": "Admin",
        "language": "Language",
        "add_info": "Add information",
        "add_info_hint": "Missing a society, a code or an alternative name?",
        "loaded_summary": "{societies} societies in {countries} countries",
        "db_error": "Could not connect to the database. Please try again in a few minutes.",
        "coming_soon": "Coming soon.",
        "search_label": "Search",
        "search_placeholder": "Code, acronym, society or institution (e.g. UNAM, Complutense, SODEUCH)",
        "filter_country": "Country",
        "filter_type": "Type",
        "filter_verified": "Verified only",
        "type_universidad": "University",
        "type_escolar": "School",
        "type_independiente": "Independent",
        "verified": "Verified",
        "no_country": "No country",
        "matched_on": "Matched: {value}",
        "results_count": "{count} results",
        "results_count_one": "1 result",
        "showing_all": "{count} societies",
        "no_results": "Nothing found for \"{query}\". Check the spelling or try the acronym.",
    },
}


def init_language():
    if "lang" not in st.session_state:
        lang = st.query_params.get("lang", DEFAULT_LANG)
        st.session_state.lang = lang if lang in LANGUAGES else DEFAULT_LANG
    # Re-set on every run: switching pages clears the URL's query params.
    st.query_params["lang"] = st.session_state.lang


def t(key: str, **kwargs) -> str:
    text = STRINGS[st.session_state.get("lang", DEFAULT_LANG)].get(key) or STRINGS[DEFAULT_LANG][key]
    return text.format(**kwargs) if kwargs else text