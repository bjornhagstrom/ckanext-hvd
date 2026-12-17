"""The EU vocabulary of high-value dataset categories (vocabulary.json, built by scripts/build_vocabulary.py).

Three levels, by EU's order number: a category (``01``), a dataset in it (``0101``) and, for inland
waterways, a dataset in that (``060201``). A value stored on a dataset is the concept URI.
"""
import json
from functools import lru_cache
from pathlib import Path

from ckan.plugins import toolkit

ELI = "http://data.europa.eu/eli/reg_impl/2023/138/oj"
SCHEME = "http://data.europa.eu/bna/asd487ae75"
HIDDEN_OPTION = "ckanext.hvd.hidden_orders"
FALLBACK_LANGUAGE = "en"


# CKAN locales whose language has another code in the vocabulary (CKAN's ``no`` is Norwegian Bokmål).
LANGUAGE_ALIASES = {"no": "nb"}


def language_code(language):
    """CKAN's locale as the vocabulary's language code: ``pt_BR`` -> ``pt``, ``sv_SE`` -> ``sv``, ``no`` -> ``nb``."""
    code = str(language or "").strip().replace("-", "_").split("_")[0].lower()
    return LANGUAGE_ALIASES.get(code, code)


def page_language():
    """The page's language, or None outside a request (then the names follow ``ckan.locale_default``)."""
    try:
        return toolkit.h.lang() or None
    except Exception:
        return None


@lru_cache(maxsize=1)
def _data():
    """The vocabulary, read once. The labels of every language are kept: about 0.4 MB, and a caller may ask for
    a language the portal does not offer (``hvd_category_labels(value, language)``)."""
    return json.loads((Path(__file__).parent / "vocabulary.json").read_text(encoding="utf-8"))


def pick_label(labels, language):
    """The label in the page's language, else the portal's default language (as ckanext-scheming's
    ``scheming_language_text``), else English, else any label ("" when there is none)."""
    for code in (language, toolkit.config.get("ckan.locale_default"), FALLBACK_LANGUAGE):
        text = labels.get(language_code(code))
        if text and text.strip():
            return text
    return next((text for text in labels.values() if text and text.strip()), "")


def concepts():
    return _data()["concepts"]


@lru_cache(maxsize=1)
def _by_uri():
    return {concept["uri"]: concept for concept in concepts()}


def get(uri):
    return _by_uri().get(uri)


def label(uri, language=None):
    concept = get(uri)
    if not concept:
        return uri
    return pick_label(concept["labels"], language) or uri


def ancestors(uri):
    """The concept's parents, nearest first (empty for a category)."""
    out, concept = [], get(uri)
    while concept and concept["parent"]:
        out.append(concept["parent"])
        concept = get(concept["parent"])
    return out


def hidden_orders():
    """Order prefixes the form does not offer (option ``ckanext.hvd.hidden_orders``, default none; 0602 is the inland waterways datasets)."""
    value = toolkit.config.get(HIDDEN_OPTION)
    return tuple(value if isinstance(value, (list, tuple)) else str(value or "").split())


def visible(concept):
    return not any(concept["order"].startswith(prefix) for prefix in hidden_orders())


def categories():
    """The top-level categories, in EU's order."""
    return [c for c in concepts() if c["parent"] is None and visible(c)]


def has_narrower(uri):
    """Whether the concept has narrower ones in the EU vocabulary, whatever the form offers (``hidden_orders``)."""
    concept = get(uri)
    return bool(concept) and any(c["order"].startswith(concept["order"]) and len(c["order"]) > len(concept["order"]) for c in concepts())


def datasets_of(category_uri):
    """Every dataset under a category (two and three levels down), in EU's order."""
    category = get(category_uri)
    return [c for c in concepts()
            if c["order"].startswith(category["order"]) and len(c["order"]) > len(category["order"]) and visible(c)]


def order_key(uri):
    concept = get(uri)
    return concept["order"] if concept else "~" + uri
