import re

RRF_K = 60


STOP_WORDS = {
    "i",
    "want",
    "need",
    "a",
    "an",
    "the",
    "for",
    "my",
    "me",
    "with",
    "and",
    "something",
    "some",
    "please",
    "to",
    "mən",
    "mene",
    "mənə",
    "üçün",
    "bir",
    "və",
    "ile",
    "ilə",
    "istəyirəm",
    "ja",
    "chce",
    "chcę",
    "dla",
    "mojej",
    "mojego",
    "z",
    "i",
    "na",
}


GENERIC_PRODUCT_WORDS = {
    "cake",
    "cakes",
    "tort",
    "tortu",
    "tortlar",
    "ciasto",
    "ciasta",
}


KEYWORD_ALIASES = {
    "oreolu": "oreo",
    "oreonun": "oreo",
    "veqan": "vegan",
    "veqanlı": "vegan",
    "wegański": "vegan",
    "wegańska": "vegan",
    "wegańskie": "vegan",
    "wegańskich": "vegan",
    "wegańskiego": "vegan",
    "karmelowe": "karmel",
    "karmelowy": "karmel",
    "karmelowa": "karmel",
    "karmelowego": "karmel",
}


def normalize_query(query: str) -> str:
    return " ".join(query.strip().split())


def extract_keywords(query: str) -> list[str]:

    query = normalize_query(query)

    words = re.findall(
        r"\w+",
        query.lower(),
        flags=re.UNICODE,
    )

    words = [word for word in words if word not in STOP_WORDS]

    normalized_words = [KEYWORD_ALIASES.get(word, word) for word in words]

    normalized_words = list(dict.fromkeys(normalized_words))

    descriptive_words = [word for word in normalized_words if word not in GENERIC_PRODUCT_WORDS]

    if descriptive_words:
        return descriptive_words

    return normalized_words


def escape_like(value: str) -> str:

    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def reciprocal_rank_fusion(
    keyword_results,
    semantic_results,
    limit,
    allowed_ids=None,
):

    scores = {}
    products = {}

    for ranking in (keyword_results, semantic_results):
        seen = set()
        for rank, product in enumerate(ranking, start=1):
            if product.id in seen or (allowed_ids is not None and product.id not in allowed_ids):
                continue
            seen.add(product.id)
            products[product.id] = product
            scores[product.id] = scores.get(product.id, 0) + 1 / (RRF_K + rank)
    ranked = sorted(scores, key=lambda key: (-scores[key], key))
    return [products[key] for key in ranked[:limit]]
