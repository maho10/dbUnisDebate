from dataclasses import dataclass

from rapidfuzz import fuzz

from unisdb.text import compact, normalize

MIN_SCORE = 70
PREFIX_SCORE = 90  # "tec" -> "TEC CEM", "UDD" -> "UDD-Concepción"


@dataclass
class Match:
    society: dict
    score: float
    matched: str


def _search_keys(society: dict) -> list[tuple[str, bool]]:
    short = [society["code"], society["society"]["acronym"], society["institution"]["acronym"]]
    long = [society["society"]["name"], society["institution"]["name"]]
    keys = [(k, True) for k in short if k] + [(k, False) for k in long if k]
    keys += [(a, len(compact(a)) <= 8) for a in society.get("aliases", [])]
    return keys


def _score(query: str, key: str, is_short: bool) -> float:
    if is_short:
        q, k = compact(query), compact(key)
        score = fuzz.ratio(q, k)
        return max(score, PREFIX_SCORE) if len(q) >= 2 and k.startswith(q) else score
    q, k = normalize(query, drop_stopwords=True), normalize(key, drop_stopwords=True)
    return max(fuzz.token_set_ratio(q, k), fuzz.ratio(q, k))


def search(query: str, societies: list[dict], limit: int = 20) -> list[Match]:
    if not normalize(query):
        return []
    matches = []
    for society in societies:
        best = max(((_score(query, key, short), key) for key, short in _search_keys(society)), default=(0, ""))
        if best[0] >= MIN_SCORE:
            matches.append(Match(society, best[0], best[1]))
    # Ties are common (token_set_ratio gives 100 to any key containing the query), so break them
    # by how closely the full query matches the society's closest key.
    q = normalize(query)
    closeness = {id(m): max(fuzz.ratio(q, normalize(k)) for k, _ in _search_keys(m.society)) for m in matches}
    matches.sort(key=lambda m: (-m.score, -closeness[id(m)], m.matched != m.society["code"]))
    return matches[:limit]