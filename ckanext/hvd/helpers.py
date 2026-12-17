"""Template helpers for the form and the display."""

from ckanext.hvd import settings, vocabulary
from ckanext.hvd.validators import as_list


def hvd_selected(value):
    """The stored value as a set of URIs."""
    return set(as_list(value))


def hvd_form_options():
    """What the form offers: the categories, and the datasets grouped by category (each with its label path)."""
    groups = []
    for category in vocabulary.categories():
        items = []
        for concept in vocabulary.datasets_of(category["uri"]):
            parent = vocabulary.get(concept["parent"])
            deep = parent is not None and parent["parent"] is not None
            items.append({"uri": concept["uri"], "deep": deep, "parent_uri": parent["uri"] if parent else "",
                          "labels": concept["labels"], "parent_labels": parent["labels"] if deep else {}})
        groups.append({"uri": category["uri"], "labels": category["labels"], "entries": items})
    return groups


def hvd_not_offered(selected):
    """Stored values the form does not offer (see ``ckanext.hvd.hidden_orders``), as [{"uri", "category"}].

    The form posts them back as they are, so saving a dataset in the form does not drop a value that was set
    another way, for example through the API.
    """
    offered = set()
    for group in hvd_form_options():
        offered.add(group["uri"])
        offered.update(item["uri"] for item in group["entries"])
    kept = sorted((uri for uri in selected if uri not in offered), key=vocabulary.order_key)
    # "category" is the top-level category the value belongs to ("" for a category itself); the form
    # stops posting the value when that category is no longer chosen.
    return [{"uri": uri, "category": (vocabulary.ancestors(uri) or [""])[-1]} for uri in kept]


def hvd_label(labels, language=None):
    return vocabulary.pick_label(labels, language or vocabulary.page_language())


def hvd_category_labels(value, language=None):
    """The labels of the stored categories, in EU's order, for readers that have no page (e.g. MCP)."""
    language = language or vocabulary.page_language()
    return [vocabulary.label(uri, language) for uri in sorted(as_list(value), key=vocabulary.order_key)]


def hvd_display(value):
    """The stored value as a nested list for the page: [{label, children: [{label, uri}]}], in EU's order."""
    uris = sorted(as_list(value), key=vocabulary.order_key)
    language = vocabulary.page_language()
    tree = []
    for uri in uris:
        concept = vocabulary.get(uri)
        if concept is None:
            continue
        if concept["parent"] is None:
            tree.append({"uri": uri, "label": vocabulary.label(uri, language), "children": []})
        else:
            top = next((node for node in tree if node["uri"] == vocabulary.ancestors(uri)[-1]), None)
            if top is not None:
                top["children"].append({"uri": uri, "label": vocabulary.label(uri, language)})
    return tree


def hvd_precise_required():
    """Whether the most precise category is required (see settings.py)."""
    return settings.precise_category_required()


def hvd_guidance_url():
    return settings.guidance_url()
