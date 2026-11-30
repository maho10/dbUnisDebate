from unisdb.text import normalize

# Country names as written in the data (Spanish) -> ISO 3166-1 alpha-2 codes.
ISO_CODES = {
    "alemania": "de", "argentina": "ar", "bolivia": "bo", "brasil": "br", "canada": "ca", "chile": "cl",
    "colombia": "co", "costa rica": "cr", "cuba": "cu", "ecuador": "ec", "el salvador": "sv", "espana": "es",
    "estados unidos": "us", "francia": "fr", "guatemala": "gt", "honduras": "hn", "italia": "it",
    "mexico": "mx", "nicaragua": "ni", "panama": "pa", "paraguay": "py", "peru": "pe", "portugal": "pt",
    "puerto rico": "pr", "reino unido": "gb", "republica dominicana": "do", "uruguay": "uy", "venezuela": "ve",
}


def flag_url(country: str) -> str | None:
    # Images, not flag emoji: Windows doesn't render flag emoji.
    code = ISO_CODES.get(normalize(country))
    return f"https://flagcdn.com/w40/{code}.png" if code else None
