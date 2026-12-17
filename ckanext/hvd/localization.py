"""Interface texts: English source, translated by CKAN when it can. Babel extracts every ``_("...")``."""


def _(message: str) -> str:
    try:
        from ckan.plugins.toolkit import _ as translate

        return translate(message)
    except Exception:
        return message
