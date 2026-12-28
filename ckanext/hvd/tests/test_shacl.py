"""The export of a high-value dataset against SEMIC's own SHACL shapes for DCAT-AP HVD 3.0.1.

ckanext/hvd/shacl/hvd-SHACL-3.0.1.ttl is SEMIC's own file (see validation.py). Warnings are allowed (the shapes' own severity);
no Violation is. Needs pyshacl.
"""
import uuid

import pytest
import rdflib
from ckan.tests import factories, helpers
from rdflib.namespace import DCTERMS

from ckanext.hvd import validation

try:
    import pyshacl
except ImportError:   # only the tests that need it are skipped, see needs_pyshacl
    pyshacl = None
needs_pyshacl = pytest.mark.skipif(pyshacl is None, reason="pyshacl is not installed")

ADDRESSES = "http://data.europa.eu/bna/c_c3de25e4"
GEOSPATIAL = "http://data.europa.eu/bna/c_ac64a52d"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.ckan_config("ckan.plugins", "hvd scheming_datasets dcat"),
    pytest.mark.ckan_config("scheming.dataset_schemas", "ckanext.hvd.tests.fixtures:hvd_schema.yaml"),
    pytest.mark.ckan_config("scheming.presets", "ckanext.scheming:presets.json ckanext.hvd:presets.json"),
    pytest.mark.ckan_config("ckanext.dcat.rdf.profiles", "euro_dcat_ap_3 hvd"),
    pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index"),
]


LICENCE = "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"
COMPLETE = {"title": "API", "endpoint_url": ["https://example.org/api"],
            "endpoint_description": "https://example.org/openapi.json", "documentation": "https://example.org/doc"}


def _dataset(service, licence=LICENCE, categories=(ADDRESSES,)):
    sysadmin = factories.Sysadmin()
    org = factories.Organization()
    return helpers.call_action(
        "package_create", context={"user": sysadmin["name"]}, name="shacl-" + uuid.uuid4().hex[:8], title="Adresser", notes="Alla adresser.",
        owner_org=org["id"], hvd_category=list(categories), contact_name="Kontakt", contact_email="kontakt@example.org",
        license_id="https://creativecommons.org/licenses/by/4.0/",
        resources=[{"url": "https://example.org/api", "name": "API", "license": licence, "access_services": [service]}])


def _exported(app, dataset):
    data = rdflib.Graph()
    data.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    # What a plain-text test schema cannot give: language tags (Fluent gives them in a real catalogue).
    for subject, predicate, value in list(data):
        if predicate in (DCTERMS.title, DCTERMS.description) and isinstance(value, rdflib.Literal) and not value.language:
            data.remove((subject, predicate, value))
            data.add((subject, predicate, rdflib.Literal(str(value), lang="sv")))
    return data


@needs_pyshacl
def test_a_complete_hvd_with_a_data_service_has_no_violation(app):
    result = validation.validate_graph(_exported(app, _dataset(COMPLETE)))
    assert result["conforms"], result["violations"]


@needs_pyshacl
@pytest.mark.parametrize("licence", ["https://creativecommons.org/licenses/by/4.0/", "https://creativecommons.org/publicdomain/zero/1.0/"])
def test_a_creative_commons_address_conforms_through_the_mapping_to_the_eu_licence(app, licence):
    result = validation.validate_graph(_exported(app, _dataset(COMPLETE, licence=licence)))
    assert result["conforms"], result["violations"]


@needs_pyshacl
@pytest.mark.ckan_config("ckanext.dcat.resource.inherit.license", "true")
def test_a_distribution_that_inherits_the_datasets_licence_conforms(app):
    """ckanext-dcat writes an inherited licence without its type (dct:LicenseDocument), which the shapes ask for."""
    result = validation.validate_graph(_exported(app, _dataset(COMPLETE, licence="")))
    assert result["conforms"], result["violations"]


@needs_pyshacl
def test_an_api_and_a_bulk_download_whose_url_is_its_download_address_and_with_an_empty_service_row_conform(app):
    dataset = _dataset(COMPLETE)
    sysadmin = factories.Sysadmin()
    empty_row = {"title": " ", "endpoint_url": [""], "endpoint_description": "", "documentation": ""}
    file = {"url": "https://example.org/a.csv", "download_url": "https://example.org/a.csv", "name": "Fil", "license": LICENCE,
            "access_services": [empty_row]}
    helpers.call_action("package_patch", context={"user": sysadmin["name"]}, id=dataset["id"], resources=dataset["resources"] + [file])
    result = validation.validate_graph(_exported(app, dataset))
    assert result["conforms"], result["violations"]


@needs_pyshacl
def test_an_api_and_an_uploaded_file_conform(app):
    dataset = _dataset(COMPLETE)
    sysadmin = factories.Sysadmin()
    upload = {"url": "adresser.csv", "url_type": "upload", "name": "Fil", "license": LICENCE}
    helpers.call_action("package_patch", context={"user": sysadmin["name"]}, id=dataset["id"], resources=dataset["resources"] + [upload])
    result = validation.validate_graph(_exported(app, dataset))
    assert result["conforms"], result["violations"]


@needs_pyshacl
def test_a_graph_without_the_documentation_page_is_a_violation(app):
    graph = _exported(app, _dataset(COMPLETE))
    for page in list(graph.triples((None, rdflib.URIRef("http://xmlns.com/foaf/0.1/page"), None))):
        graph.remove(page)
    result = validation.validate_graph(graph)
    assert not result["conforms"]
    assert any(f["path"] == "foaf:page" for f in result["violations"])
    assert all("[" not in f["message"] for f in result["violations"])   # not pyshacl's dump of the whole node


@needs_pyshacl
def test_the_action_checks_a_stored_dataset(app):
    dataset = _dataset(COMPLETE)
    sysadmin = factories.Sysadmin()
    result = helpers.call_action("hvd_validate_dataset", context={"user": sysadmin["name"]}, id=dataset["name"])
    # A plain-text test schema gives no language tags, so title and description may be found; nothing else.
    assert {f["path"] for f in result["violations"]} <= {"dc1:title", "dc1:description", "dct:title", "dct:description"}, result


@needs_pyshacl
def test_the_page_shows_the_result_to_an_editor(app):
    dataset = _dataset(COMPLETE)
    sysadmin = factories.SysadminWithToken()
    html = app.get("/dataset/%s/hvd-validate" % dataset["name"], headers={"Authorization": sysadmin["token"]}).get_data(as_text=True)
    assert "Check against DCAT-AP HVD" in html
    if pyshacl:   # a result (the alert with role="status"), not the error alert
        assert 'role="status"' in html and 'role="alert"' not in html
    else:
        assert "pyshacl" in html
    assert 'href="/dataset/%s"' % dataset["name"] in html


def test_the_page_is_refused_for_a_visitor(app):
    dataset = _dataset(COMPLETE)
    app.get("/dataset/%s/hvd-validate" % dataset["name"], status=403)


def test_the_page_does_not_tell_that_a_private_dataset_is_there(app):
    """As CKAN's dataset page: a private dataset the user may not read answers 404, as one that does not exist."""
    dataset = _dataset(COMPLETE)
    helpers.call_action("package_patch", context={"user": factories.Sysadmin()["name"]}, id=dataset["id"], private=True)
    user = factories.UserWithToken()
    private = app.get("/dataset/%s/hvd-validate" % dataset["name"], headers={"Authorization": user["token"]}, status=404)
    missing = app.get("/dataset/no-such-dataset/hvd-validate", headers={"Authorization": user["token"]}, status=404)
    message = "Dataset not found or you have no permission to view it"
    assert message in private.get_data(as_text=True) and message in missing.get_data(as_text=True)
    assert dataset["title"] not in private.get_data(as_text=True)


@pytest.mark.ckan_config("ckan.auth.reveal_private_datasets", "true")
def test_the_page_tells_a_signed_in_user_when_the_portal_reveals_private_datasets(app):
    dataset = _dataset(COMPLETE)
    helpers.call_action("package_patch", context={"user": factories.Sysadmin()["name"]}, id=dataset["id"], private=True)
    user = factories.UserWithToken()
    app.get("/dataset/%s/hvd-validate" % dataset["name"], headers={"Authorization": user["token"]}, status=403)
    visitor = app.get("/dataset/%s/hvd-validate" % dataset["name"], follow_redirects=False, status=302)
    assert "/user/login" in visitor.headers["Location"]


@needs_pyshacl
def test_a_licence_document_is_judged_by_its_address_and_the_message_names_it():
    """The shapes' permissive rule asks a licence to be tied to one in the EU's vocabulary; the EU's own address is one."""
    for address, warned in (("http://publications.europa.eu/resource/authority/licence/CC_BY_4_0", False),
                            ("http://example.org/own-licence", True)):
        graph = rdflib.Graph()
        graph.add((rdflib.URIRef(address), rdflib.RDF.type, DCTERMS.LicenseDocument))
        found = [f for f in validation.validate_graph(graph)["warnings"] if "not tied" in f["message"]]
        assert bool(found) is warned, address
        assert all(f["value"] == address for f in found)


@needs_pyshacl
def test_a_contact_point_without_email_or_web_address_gets_a_text_not_pyshacls():
    graph = rdflib.Graph()
    graph.parse(data='@prefix vcard: <http://www.w3.org/2006/vcard/ns#> . <http://example.org/d> '
                     '<http://www.w3.org/ns/dcat#contactPoint> [ a vcard:Organization ; vcard:fn "Kontakt" ] .', format="turtle")
    messages = [f["message"] for key in ("violations", "warnings") for f in validation.validate_graph(graph)[key]]
    assert "The contact point needs an e-mail address or a web address." in messages
    assert not any(m.startswith("Node ") for m in messages), messages


@needs_pyshacl
def test_a_data_services_contact_point_without_email_or_web_address_gets_a_text_not_pyshacls():
    """The data service's rule wraps the or-rule in sh:node, which pyshacl words differently ("Value does not conform to Shape")."""
    graph = rdflib.Graph()
    graph.parse(data='@prefix vcard: <http://www.w3.org/2006/vcard/ns#> . @prefix dcat: <http://www.w3.org/ns/dcat#> . '
                     '<http://example.org/s> a dcat:DataService ; dcat:contactPoint [ a vcard:Organization ; vcard:fn "Kontakt" ] .',
                format="turtle")
    found = [f for key in ("violations", "warnings") for f in validation.validate_graph(graph)[key]]
    assert any(f["path"] == "dcat:contactPoint" and f["message"] == "The contact point needs an e-mail address or a web address."
               for f in found), found
    # The graph has nothing else a service needs (legislation and more): only the contact point's findings are judged here.
    assert not any(f["message"].startswith(("Node ", "Value does not conform")) for f in found if f["path"] == "dcat:contactPoint"), found


def test_the_dataset_page_links_to_the_check_for_an_editor(app):
    dataset = _dataset(COMPLETE)
    sysadmin = factories.SysadminWithToken()
    html = app.get("/dataset/" + dataset["name"], headers={"Authorization": sysadmin["token"]}).get_data(as_text=True)
    assert "/dataset/%s/hvd-validate" % dataset["name"] in html


@needs_pyshacl
def test_a_licence_that_is_not_cc0_or_cc_by_is_a_violation(app, monkeypatch):
    # Saving such a dataset is refused (validators.hvd_licence), so the export is made with that check out of the way.
    monkeypatch.setattr("ckanext.hvd.validators.licence_problems", lambda *args: [])
    by_nc = "http://publications.europa.eu/resource/authority/licence/CC_BYNC_4_0"
    result = validation.validate_graph(_exported(app, _dataset(COMPLETE, licence=by_nc)))
    assert any("CC0 or CC BY 4.0" in f["message"] for f in result["violations"]), result["violations"]


@needs_pyshacl
def test_a_category_that_has_narrower_ones_is_not_the_most_precise_and_the_dataset_under_it_is(app, monkeypatch):
    monkeypatch.setattr("ckanext.hvd.settings.precise_category_required", lambda: False)
    general = validation.validate_graph(_exported(app, _dataset(COMPLETE, categories=(GEOSPATIAL,))))
    assert any("most precise category" in f["message"] for f in general["warnings"]), general   # a warning while the option is off
    assert validation.validate_graph(_exported(app, _dataset(COMPLETE, categories=(ADDRESSES,))))["conforms"]


@needs_pyshacl
def test_with_the_requirement_off_the_category_finding_is_a_warning_that_says_it_is_required(app, monkeypatch):
    monkeypatch.setattr("ckanext.hvd.settings.precise_category_required", lambda: False)
    result = validation.validate_graph(_exported(app, _dataset(COMPLETE, categories=(GEOSPATIAL,))))
    assert not any("most precise" in f["message"] for f in result["violations"])
    assert result["conforms"], result["violations"]
    assert not any("granular" in f["message"] for f in result["warnings"]), result["warnings"]
    warning = next(f for f in result["warnings"] if "most precise category is required" in f["message"])
    assert "switched off on this portal" in warning["message"]


@needs_pyshacl
@pytest.mark.parametrize("resources", [[{"url": "https://example.org/data.csv", "name": "Fil"}], []])
def test_a_dataset_without_any_api_gets_findings_in_the_pages_language_and_without_internal_addresses(app, monkeypatch, resources):
    # Saving is refused by the checks the export is made to show, so they are out of the way here.
    monkeypatch.setattr("ckanext.hvd.validators.licence_problems", lambda *args: [])
    monkeypatch.setattr("ckanext.hvd.validators.distribution_problem", lambda *args, **kwargs: None)
    sysadmin = factories.Sysadmin()
    dataset = helpers.call_action(
        "package_create", context={"user": sysadmin["name"]}, name="shacl-" + uuid.uuid4().hex[:8], title="Adresser", notes="Alla adresser.",
        owner_org=factories.Organization()["id"], hvd_category=[ADDRESSES], contact_name="Kontakt", contact_email="kontakt@example.org",
        license_id="https://creativecommons.org/licenses/by/4.0/", resources=resources)
    result = validation.validate_graph(_exported(app, dataset))
    findings = result["violations"] + result["warnings"]
    assert findings
    for finding in findings:
        assert not finding["message"].startswith("Less than"), finding
        assert "localhost" not in finding["message"] and "/dataset/" not in finding["message"], finding
        assert "/dataset/" not in finding["value"], finding
