"""Scheming validator for the hvd_category field."""
import json
import re

from ckan import plugins
from ckan.plugins import toolkit
from ckan.lib.navl.dictization_functions import StopOnError, missing

from ckanext.hvd import settings, vocabulary
from ckanext.hvd.localization import _


def as_list(value):
    """A stored or posted value as a list of strings: a list, a JSON list, a comma-separated string or one value."""
    if value is None or value is missing:
        return []
    if isinstance(value, (list, tuple)):
        return [str(part).strip() for part in value if str(part).strip()]
    text = str(value).strip()
    if text.startswith("["):
        try:
            return as_list(json.loads(text))
        except ValueError:
            pass
    return [part.strip() for part in text.replace("\n", ",").split(",") if part.strip()]


def normalise(values):
    """Known URIs only (raises ValueError with the unknown one), every parent added, in EU's order, no repeats."""
    out = set()
    for uri in values:
        if vocabulary.get(uri) is None:
            raise ValueError(uri)
        out.add(uri)
        out.update(vocabulary.ancestors(uri))
    return sorted(out, key=vocabulary.order_key)




def imprecise_categories(values):
    """The chosen categories that have narrower datasets under them while none of those is chosen (HVD 3.0.1: the most precise
    category must be used), at any level: also a dataset with datasets under it (0602, inland waterways), and whatever the form
    offers (``hidden_orders``), as the HVD 3.0.1 shapes judge the vocabulary. `values` is the normalised list, so every parent of a
    chosen dataset is in it."""
    return [uri for uri in values
            if vocabulary.has_narrower(uri)
            and not any(uri in vocabulary.ancestors(other) for other in values)]


def _imprecise_message(uris):
    names = ", ".join(vocabulary.label(uri, vocabulary.page_language()) for uri in uris)
    return _("Choose the dataset under the category ({category}). DCAT-AP HVD 3.0.1 requires the most precise category.").format(
        category=names)


def hvd_category(key, data, errors, context):
    """The value is a list of concept URIs. Choosing a dataset also stores its category (and its dataset, for a
    sub-dataset), so a category is always there when anything is. Empty means the dataset is not an HVD. A category with datasets
    under it needs one of them, unless a sysadmin has switched that requirement off (settings.py)."""
    values = as_list(data.get(key))
    if not values:
        data.pop(key, None)
        raise StopOnError
    try:
        data[key] = normalise(values)
    except ValueError as unknown:
        errors[key].append(_("Unknown high-value dataset category: {value}").format(value=unknown))
        raise StopOnError
    imprecise = imprecise_categories(data[key]) if settings.precise_category_required() else []
    if imprecise:
        errors[key].append(_imprecise_message(imprecise))


# The DCAT-AP HVD 3.0.1 shapes accept two licences only, by the EU's own addresses, or a licence mapped to one of them in the export:
# CC BY 4.0 and CC0. The addresses below mean exactly one of the two (CC0 has a single version, so opendefinition.org's page for
# it, CKAN's own cc-zero, is CC0 too); CKAN's own cc-by points at a page for every version of CC BY, so it is not CC BY 4.0.
EU_LICENCES = {
    "CC_BY_4_0": "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0",
    "CC0": "http://publications.europa.eu/resource/authority/licence/CC0",
}
_PAGE = r"(?:/(?:(?:deed|legalcode)(?:\.[a-z]{2,3}(?:[-_][A-Za-z0-9]+)?)?)?)?"
_EQUIVALENTS = (
    (re.compile(r"https?://publications\.europa\.eu/resource/authority/licence/CC_BY_4_0"), "CC_BY_4_0"),
    (re.compile(r"https?://publications\.europa\.eu/resource/authority/licence/CC0"), "CC0"),
    (re.compile(r"https?://(?:www\.)?creativecommons\.org/licenses/by/4\.0" + _PAGE, re.IGNORECASE), "CC_BY_4_0"),
    (re.compile(r"https?://(?:www\.)?creativecommons\.org/publicdomain/zero/1\.0" + _PAGE, re.IGNORECASE), "CC0"),
    (re.compile(r"https?://(?:www\.)?opendefinition\.org/licenses/cc-zero/?", re.IGNORECASE), "CC0"),
    (re.compile(r"https?://spdx\.org/licenses/CC-BY-4\.0(?:\.html)?"), "CC_BY_4_0"),
    (re.compile(r"https?://spdx\.org/licenses/CC0-1\.0(?:\.html)?"), "CC0"),
)
DCAT_INHERIT_LICENCE = "ckanext.dcat.resource.inherit.license"


def eu_licence(value):
    """The EU licence address the shapes accept (CC BY 4.0 or CC0) that an exported licence means, or None. Only an address counts:
    ckanext-dcat writes a licence that does not start with http:// or https:// as text, which the shapes refuse."""
    text = str(value or "").strip()
    if not text.startswith(("http://", "https://")):
        return None
    for pattern, name in _EQUIVALENTS:
        if pattern.fullmatch(text):
            return EU_LICENCES[name]
    return None


def licence_address(licence_id):
    """The address of a dataset's licence, which ckanext-dcat writes on a distribution that inherits it: the licence id if it is an
    address, else the address CKAN's licence list gives that id (empty if it has none, as for CKAN's notspecified)."""
    text = str(licence_id or "").strip()
    if not text or text.startswith(("http://", "https://")):
        return text
    for item in toolkit.get_action("license_list")({"ignore_auth": True}, {}):
        if item.get("id") == text:
            return str(item.get("url") or "").strip()
    return ""


def licence_allowed(value):
    """Whether a licence id or address is exported as CC BY 4.0 or CC0."""
    return eu_licence(licence_address(value)) is not None


def inherits_licence():
    """Whether ckanext-dcat gives a distribution without its own licence the dataset's (off by default)."""
    return toolkit.asbool(toolkit.config.get(DCAT_INHERIT_LICENCE, False))


def _dataset_licence_message(value):
    return _("A high-value dataset must be published under CC0 or CC BY 4.0. The export cannot give the licence '{licence}' as one "
             "of them: a licence without a version, such as CKAN's own cc-by, is not CC BY 4.0.").format(licence=str(value).strip())


def _licence_message(value):
    return _("A high-value dataset must be published under CC0 or CC BY 4.0, given as the licence's address (for example "
             "https://creativecommons.org/licenses/by/4.0/). The licence '{licence}' is not given as one of them.").format(
        licence=str(value).strip())


def _no_licence_message(dataset_licence):
    if str(dataset_licence or "").strip() and not inherits_licence():
        return _("A distribution of a high-value dataset needs its own licence, CC0 or CC BY 4.0: this portal does not pass the "
                 "dataset's licence on to its distributions.")
    return _("A distribution of a high-value dataset needs a licence, CC0 or CC BY 4.0.")


def licence_problems(dataset_licence, resource_licences):
    """[(None or resource index, message)]: the dataset's licence, and the licence each distribution is exported with (its own, else
    the dataset's when ckanext-dcat passes it on), must be CC BY 4.0 or CC0. A distribution with the dataset's licence is reported
    once, on the dataset."""
    found = []
    dataset_licence = str(dataset_licence or "").strip()
    if dataset_licence == "notspecified":   # CKAN's "License not specified": no licence, so each distribution needs its own
        dataset_licence = ""
    if dataset_licence and not licence_allowed(dataset_licence):
        found.append((None, _dataset_licence_message(dataset_licence)))
    inherited = inherits_licence() and bool(licence_address(dataset_licence))
    for index, own in resource_licences:
        own = str(own or "").strip()
        if own:
            if eu_licence(own) is None:
                found.append((index, _licence_message(own)))
        elif not inherited:
            found.append((index, _no_licence_message(dataset_licence)))
    return found


def _resource_indexes(data):
    return sorted({flat_key[1] for flat_key in data if flat_key[:1] == ("resources",) and len(flat_key) > 2})


def _present(value):
    return value is not missing and str(value or "").strip()


def hvd_licence(key, data, errors, context):
    """Runs on hvd_category, so only for a high-value dataset: the licences, as licence_problems. As with the data services,
    actions.py repeats the check for a dataset that becomes an HVD without its resources being edited."""
    if not data.get(key):
        return
    dataset_licence = data.get(("license_id",))
    dataset_licence = dataset_licence if _present(dataset_licence) else ""
    resources = [(index, data.get(("resources", index, "license")) if _present(data.get(("resources", index, "license"))) else "")
                 for index in _resource_indexes(data)]
    for index, message in licence_problems(dataset_licence, resources):
        place = ("license_id",) if index is None else ("resources", index, "license")
        errors.setdefault(place, []).append(message)


# What DCAT-AP HVD 3.0.1 asks of a data service (SHACL: DataService title, endpoint description, documentation; Article 3.3 of
# the implementing regulation), the field name in ckanext-dcat's access_services and the message shown to the editor.
def _requirements():
    return (
        ("title", _("a name")),
        ("endpoint_description", _("a link to the API description (OpenAPI or Swagger)")),
        ("documentation", _("a documentation page (a web address)")),
    )


_ILLEGAL = re.compile(r'[\x00-\x20\x7f<>"{}|\\^`]')   # characters that cannot be in an IRI (also controls); rdflib refuses to write them


def web_address(value):
    """An http(s) address that can be written as an IRI."""
    text = str(value or "").strip()
    return text.lower().startswith(("http://", "https://")) and not _ILLEGAL.search(text)


def email_address(value):
    """A plain e-mail address (also with a mailto: prefix) that can be written as an IRI."""
    text = str(value or "").strip()
    text = text[7:] if text.lower().startswith("mailto:") else text
    return bool(re.fullmatch(r"[^@\s<>\"{}|\\^`]+@[^@\s<>\"{}|\\^`]+", text))


# The key ckanext-dcat adds to a data service row itself while exporting; it says nothing about what the editor entered.
_DCAT_OWN = ("access_service_ref",)


def empty_service(service):
    """Whether a data service row is empty: the form stores one with every field blank (and the endpoint as an empty list) when the
    editor fills in nothing. An empty row is no data service: not checked, and left out of an HVD's export."""
    if not isinstance(service, dict):
        return True
    for key, value in service.items():
        if key in _DCAT_OWN:
            continue
        values = value if isinstance(value, (list, tuple)) else [value]
        if any(str(part or "").strip() for part in values if part is not missing):
            return False
    return True


def service_list(value):
    """A resource's access_services as a list of dicts (stored as a list or a JSON string)."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    return [item for item in (value or []) if isinstance(item, dict)] if isinstance(value, (list, tuple)) else []


def distribution_problem(services, registry_ids, download_url, url_type=None, url=None):
    """HVD 3.0.1 (the shapes' xone on a distribution): it is an API (a data service) or a bulk download (dcat:downloadURL, from the
    resource's download_url, or an uploaded file, whose address the export gives as its download address), not both and not neither.
    ckanext-dcat writes a resource's url as dcat:accessURL, which is neither."""
    if _present(download_url) and not web_address(download_url):
        return _("The download address must be a web address that starts with http:// or https://.")
    has_service = any(not empty_service(service) for service in services) or bool(registry_services(registry_ids))
    has_download = bool(_present(download_url)) or (str(url_type or "") == "upload" and bool(_present(url)))
    if has_service == has_download:
        return _("A distribution of a high-value dataset is either an API (a data service) or a bulk download (a download address), "
                 "not both and not neither.")
    return None


def service_problems(service):
    """What a data service of a high-value dataset lacks, as [(field, text)]. An empty row is no service. The documentation page is
    written as an address in the export, so it must be one."""
    if empty_service(service):
        return []
    problems = [(field, text) for field, text in _requirements()
                if not str(service.get(field) or "").strip() or (field == "documentation" and not web_address(service.get(field)))]
    if str(service.get("contact_email") or "").strip() and not email_address(service["contact_email"]):
        problems.append(("contact_email", _("a contact that is an e-mail address")))
    if str(service.get("license") or "").strip() and eu_licence(service["license"]) is None:
        problems.append(("license", _("a licence given as the address of CC0 or CC BY 4.0, if it has its own")))
    return problems


def _services(data, index):
    """The data services of resource `index` as {row: {field: value}}, from the flattened keys the validators see
    (('resources', 0, 'access_services', 0, 'title')), or from a JSON string in ('resources', 0, 'access_services') when the schema
    does not split the field into subfields."""
    rows = {}
    for flat_key, item in data.items():
        if flat_key[:3] == ("resources", index, "access_services") and len(flat_key) == 5:
            rows.setdefault(flat_key[3], {})[flat_key[4]] = item
    if not rows and _present(data.get(("resources", index, "access_services"))):
        rows = dict(enumerate(service_list(data[("resources", index, "access_services")])))
    return rows


def _message(text):
    return _("A data service of a high-value dataset needs {missing}.").format(missing=text)


def registry_services(value):
    """The data services a resource points at through ``access_service_ids`` (ckanext-data-service-registry), as dicts. The registry
    is an optional dependency: without it (not installed, or its plugin not loaded), or for an id it does not know, nothing is returned."""
    if not plugins.plugin_loaded("data_service_registry"):
        return []
    try:
        from ckanext.data_service_registry import model as registry
    except ImportError:
        return []
    out = []
    for service_id in as_list(value):
        item = registry.get(service_id)
        if item is not None:
            out.append(item.as_dict())
    return out


def _registry_message(service, text):
    return _("The data service '{service}' in the registry needs {missing}. Complete it in the data service registry.").format(
        service=service.get("title") or service.get("id"), missing=text)


def hvd_data_services(key, data, errors, context):
    """Runs on hvd_category, so only for a high-value dataset: each of its data services must be complete (3.0.1 makes the
    API description mandatory; the SHACL shapes also ask for a name and a documentation page). The error goes on the missing
    field's own key, where the form looks for it. CKAN validates only the resources that changed, so actions.py repeats the check
    for a dataset that becomes an HVD without its resources being edited."""
    if not data.get(key):
        return
    for index in _resource_indexes(data):
        services = _services(data, index)
        whole = not any(key[:3] == ("resources", index, "access_services") and len(key) == 5 for key in data)
        for row, service in sorted(services.items()):
            for field, text in service_problems(service):
                place = ("resources", index, "access_services") if whole else ("resources", index, "access_services", row, field)
                errors.setdefault(place, []).append(_message(text))
        for service in registry_services(data.get(("resources", index, "access_service_ids"))):
            for _field, text in service_problems(service):
                errors.setdefault(("resources", index, "access_service_ids"), []).append(_registry_message(service, text))
        download = ("resources", index, "download_url")
        problem = distribution_problem(list(services.values()), data.get(("resources", index, "access_service_ids")), data.get(download),
                                       data.get(("resources", index, "url_type")), data.get(("resources", index, "url")))
        if problem:
            errors.setdefault(download if download in data else ("resources", index, "url"), []).append(problem)


def package_problems(package):
    """The same checks on a package dict (resources with access_services as a list or a JSON string): [message, ...]."""
    categories = as_list(package.get("hvd_category"))
    if not categories:
        return []
    found = []
    resources = package.get("resources") or []
    for index, message in licence_problems(package.get("license_id"), [(i, r.get("license")) for i, r in enumerate(resources)]):
        found.append(message if index is None else _("Resource {resource}: {problem}").format(resource=index + 1, problem=message))
    for number, resource in enumerate(resources, start=1):
        services = service_list(resource.get("access_services"))
        for row, service in enumerate(services, start=1):
            for _field, text in service_problems(service):
                found.append(_("Resource {resource}, data service {service}: it needs {missing}.").format(
                    resource=number, service=row, missing=text))
        for service in registry_services(resource.get("access_service_ids")):
            for _field, text in service_problems(service):
                found.append(_("Resource {resource}: {problem}").format(resource=number, problem=_registry_message(service, text)))
        problem = distribution_problem(services, resource.get("access_service_ids"), resource.get("download_url"), resource.get("url_type"),
                                       resource.get("url"))
        if problem:
            found.append(_("Resource {resource}: {problem}").format(resource=number, problem=problem))
    return found
