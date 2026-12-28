"""Options a sysadmin may change on CKAN's configuration page (/ckan-admin/config); the server's configuration is the default.

``ckanext.hvd.require_precise_category``: DCAT-AP HVD 3.0.1 requires the most precise category, so a dataset that names only a
category with narrower datasets under it is refused. Switched off, it is saved and the check page warns instead (validation.py).
``ckanext.hvd.guidance_url``: the catalogue's own page about which datasets may be marked, linked from the form.
"""
from ckan.plugins import toolkit

from ckanext.hvd.localization import _

PRECISE = "ckanext.hvd.require_precise_category"
GUIDANCE = "ckanext.hvd.guidance_url"
_OFF = ("false", "0", "off", "no")


def precise_category_required():
    """True unless the option is switched off: "false" (or another off word) in the configuration file or saved on the page. The
    option is declared as text, since CKAN's app_globals.reset turns a false bool into an empty value; empty means the default, on."""
    value = toolkit.config.get(PRECISE)
    return str(True if value is None else value).strip().lower() not in _OFF


def guidance_url():
    """The page's address, or "" when it is not an http(s) address (a value in the configuration file is not checked when saved)."""
    text = str(toolkit.config.get(GUIDANCE) or "").strip()
    return text if text.lower().startswith(("http://", "https://")) else ""


def _on_off(value):
    text = ("" if value is None else str(value)).strip().lower()
    if text in ("true", "on", "1", "yes"):
        return "true"
    if text in _OFF:
        return "false"
    raise toolkit.Invalid(_("Choose on or off."))


def _address(value):
    text = str(value or "").strip()
    if text and not text.lower().startswith(("http://", "https://")):
        raise toolkit.Invalid(_("Enter a web address that starts with http:// or https://."))
    return text


def update_config_schema(schema):
    ignore_missing = toolkit.get_validator("ignore_missing")
    unicode_safe = toolkit.get_validator("unicode_safe")
    schema.update({
        PRECISE: [ignore_missing, unicode_safe, _on_off],
        GUIDANCE: [ignore_missing, unicode_safe, _address],
    })
    return schema
