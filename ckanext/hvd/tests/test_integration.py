"""The field in a real dataset form and page, and the export, with ckanext-scheming and ckanext-dcat."""
import pytest
import rdflib
from ckan.logic import NotAuthorized, ValidationError
from ckan.plugins import toolkit
from ckan.tests import factories, helpers
from rdflib.namespace import DCAT

GEOSPATIAL = "http://data.europa.eu/bna/c_ac64a52d"
ADDRESSES = "http://data.europa.eu/bna/c_c3de25e4"
ELI = rdflib.URIRef("http://data.europa.eu/eli/reg_impl/2023/138/oj")
DCATAP = rdflib.Namespace("http://data.europa.eu/r5r/")
CC_BY = "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"
# A bulk download as the HVD rules want it: a download address and a licence of its own.
FILE = {"url": "https://example.org/a.csv", "name": "Fil", "download_url": "https://example.org/a.csv", "license": CC_BY}

pytestmark = [
    pytest.mark.integration,
    pytest.mark.ckan_config("ckan.plugins", "hvd scheming_datasets dcat"),
    pytest.mark.ckan_config("scheming.dataset_schemas", "ckanext.hvd.tests.fixtures:hvd_schema.yaml"),
    pytest.mark.ckan_config("scheming.presets", "ckanext.scheming:presets.json ckanext.hvd:presets.json"),
    pytest.mark.ckan_config("ckanext.dcat.rdf.profiles", "euro_dcat_ap_3 hvd"),
    pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index"),
]


def _dataset(**fields):
    sysadmin = factories.Sysadmin()
    org = factories.Organization()
    fields = dict({"name": "adresser", "resources": [dict(FILE)]}, **fields)
    return helpers.call_action("package_create", context={"user": sysadmin["name"]}, title="Adresser", owner_org=org["id"], **fields)


def test_choosing_a_dataset_stores_it_with_its_category():
    dataset = _dataset(hvd_category=[ADDRESSES])
    assert helpers.call_action("package_show", id=dataset["id"])["hvd_category"] == [GEOSPATIAL, ADDRESSES]


def test_a_dataset_without_a_choice_has_no_field():
    dataset = _dataset()
    assert not helpers.call_action("package_show", id=dataset["id"]).get("hvd_category")


def test_an_unknown_value_is_refused():
    with pytest.raises(Exception) as error:
        _dataset(hvd_category=["http://example.org/nope"])
    assert "Unknown high-value dataset category" in str(error.value)


def test_the_form_has_the_checkbox_the_categories_and_the_datasets(app):
    sysadmin = factories.SysadminWithToken()
    html = app.get("/dataset/new", headers={"Authorization": sysadmin["token"]}).get_data(as_text=True)
    assert "data-hvd-toggle" in html and "data-hvd-categories" in html and "data-hvd-items" in html
    assert html.count('data-category="http://data.europa.eu/bna/c_') == 6
    assert "Geospatial" in html and "Addresses" in html
    # Nothing is hidden by default: the inland waterways datasets are offered.
    assert "Fairway" in html


@pytest.mark.ckan_config("ckanext.hvd.hidden_orders", "0602")
def test_the_form_leaves_out_what_hidden_orders_names(app):
    sysadmin = factories.SysadminWithToken()
    html = app.get("/dataset/new", headers={"Authorization": sysadmin["token"]}).get_data(as_text=True)
    assert "Geospatial" in html and "Fairway" not in html


def test_the_form_marks_what_is_chosen(app):
    sysadmin = factories.SysadminWithToken()
    dataset = _dataset(hvd_category=[ADDRESSES])
    html = app.get("/dataset/edit/" + dataset["name"], headers={"Authorization": sysadmin["token"]}).get_data(as_text=True)
    assert 'data-hvd-toggle checked' in html
    assert f'value="{ADDRESSES}" selected' in html and f'value="{GEOSPATIAL}" selected' in html


def test_the_page_shows_the_category_and_the_dataset(app):
    dataset = _dataset(hvd_category=[ADDRESSES])
    html = app.get("/dataset/" + dataset["name"]).get_data(as_text=True)
    assert "hvd-badge" in html and "Geospatial" in html and "Addresses" in html
    assert "_hvd.css" in html   # the badge's style is loaded on the page too, not only in the form


def test_the_export_marks_the_dataset_and_its_distributions(app):
    dataset = _dataset(hvd_category=[ADDRESSES])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    subject = next(graph.subjects(rdflib.RDF.type, DCAT.Dataset))
    assert (subject, DCATAP.applicableLegislation, ELI) in graph
    assert {str(o) for o in graph.objects(subject, DCATAP.hvdCategory)} == {ADDRESSES}   # the most precise one only (HVD 3.0.1)
    distribution = next(graph.objects(subject, DCAT.distribution))
    assert (distribution, DCATAP.applicableLegislation, ELI) in graph


def test_a_dataset_that_is_not_an_hvd_has_no_marks(app):
    dataset = _dataset()
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    assert not list(graph.triples((None, DCATAP.applicableLegislation, ELI)))
    assert not list(graph.triples((None, DCATAP.hvdCategory, None)))


@pytest.mark.ckan_config("ckanext.hvd.hidden_orders", "0602")
def test_a_stored_value_the_form_does_not_offer_is_kept_in_the_form(app, monkeypatch):
    monkeypatch.setattr("ckanext.hvd.settings.precise_category_required", lambda: False)   # 0602 alone is not the most precise
    waterways = "http://data.europa.eu/bna/c_b151a0ba"
    sysadmin = factories.SysadminWithToken()
    dataset = _dataset(hvd_category=[waterways])
    html = app.get("/dataset/edit/" + dataset["name"], headers={"Authorization": sysadmin["token"]}).get_data(as_text=True)
    mobility = "http://data.europa.eu/bna/c_b79e35eb"
    assert f'<input type="hidden" name="hvd_category" value="{waterways}" data-hvd-kept data-category="{mobility}">' in html
    # A value the form offers is not repeated as a hidden input.
    assert 'value="%s" data-hvd-kept' % mobility not in html


def _with_service(service, **fields):
    sysadmin = factories.Sysadmin()
    org = factories.Organization()
    return helpers.call_action(
        "package_create", context={"user": sysadmin["name"]}, name="tjanst", title="Tjänst", owner_org=org["id"],
        resources=[{"url": "https://example.org/api", "name": "API", "license": CC_BY, "access_services": [service]}], **fields)


COMPLETE = {"title": "API", "endpoint_url": ["https://example.org/api"],
            "endpoint_description": "https://example.org/openapi.json", "documentation": "https://example.org/doc"}


def test_a_complete_data_service_of_an_hvd_is_saved():
    dataset = _with_service(COMPLETE, hvd_category=[ADDRESSES])
    assert dataset["resources"][0]["access_services"]


def test_a_data_service_of_an_hvd_needs_the_api_description_and_a_documentation_page():
    with pytest.raises(Exception) as error:
        _with_service({"title": "API", "endpoint_url": ["https://example.org/api"]}, hvd_category=[ADDRESSES])
    assert "API description" in str(error.value) and "documentation page" in str(error.value)


def test_the_same_data_service_is_fine_when_the_dataset_is_not_an_hvd():
    assert _with_service({"title": "API", "endpoint_url": ["https://example.org/api"]})["resources"][0]["access_services"]


def test_a_dataset_that_becomes_an_hvd_with_an_incomplete_service_is_refused():
    """CKAN validates only the resources that changed; a category added to the dataset alone must still be checked."""
    dataset = _with_service({"title": "API", "endpoint_url": ["https://example.org/api"]})
    sysadmin = factories.Sysadmin()
    with pytest.raises(Exception) as error:
        helpers.call_action("package_patch", context={"user": sysadmin["name"]}, id=dataset["id"], hvd_category=[ADDRESSES])
    assert "API description" in str(error.value)
    assert not helpers.call_action("package_show", id=dataset["id"]).get("hvd_category")


def test_a_documentation_text_that_is_no_address_is_refused():
    with pytest.raises(Exception) as error:
        _with_service(dict(COMPLETE, documentation="se wiki"), hvd_category=[ADDRESSES])
    assert "documentation page" in str(error.value)


def test_a_services_own_contact_email_is_its_contact_point(app):
    dataset = _with_service(dict(COMPLETE, contact_email="api@example.org"), hvd_category=[ADDRESSES])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    service = next(graph.subjects(rdflib.RDF.type, DCAT.DataService))
    contact = graph.value(service, DCAT.contactPoint)
    assert str(graph.value(contact, rdflib.URIRef("http://www.w3.org/2006/vcard/ns#hasEmail"))) == "mailto:api@example.org"


def test_a_contact_that_is_no_e_mail_address_is_refused():
    with pytest.raises(Exception) as error:
        _with_service(dict(COMPLETE, contact_email="Kundtjänst"), hvd_category=[ADDRESSES])
    assert "e-mail address" in str(error.value)


def test_a_category_alone_is_refused_unless_a_sysadmin_has_switched_the_requirement_off():
    with pytest.raises(ValidationError) as refused:
        _dataset(hvd_category=[GEOSPATIAL])
    assert "most precise category" in str(refused.value)


def test_the_configuration_page_saves_the_option_and_the_validator_follows(app):
    sysadmin = factories.Sysadmin()
    headers = {"Authorization": factories.APIToken(user=sysadmin["name"])["token"]}
    page = app.get("/ckan-admin/config", headers=headers)
    assert "ckanext.hvd.require_precise_category" in page.body and "Require the most precise category" in page.body
    helpers.call_action("config_option_update", context={"user": sysadmin["name"]},
                        **{"ckanext.hvd.require_precise_category": "false"})
    try:
        dataset = _dataset(hvd_category=[GEOSPATIAL])
        assert helpers.call_action("package_show", id=dataset["id"])["hvd_category"] == [GEOSPATIAL]
    finally:   # forget the saved value, so that no later test starts with it (the database row and the live option)
        import ckan.model as ckan_model
        from ckan.common import config
        from ckan.lib import app_globals

        ckan_model.delete_system_info("ckanext.hvd.require_precise_category")
        config.pop("ckanext.hvd.require_precise_category", None)
        app_globals.reset()


@pytest.mark.parametrize("licence", ["cc-nc", "cc-by"])
def test_a_licence_that_is_not_given_as_cc0_or_cc_by_4_is_refused_for_an_hvd(licence):
    """CKAN's own cc-by points at a page for every version of CC BY, so the export cannot say it is CC BY 4.0."""
    with pytest.raises(ValidationError) as refused:
        _dataset(hvd_category=[ADDRESSES], license_id=licence)
    assert "CC0 or CC BY 4.0" in str(refused.value) and "license_id" in refused.value.error_dict


def test_cc_zero_and_the_address_of_cc_by_4_are_accepted_for_an_hvd():
    assert _dataset(hvd_category=[ADDRESSES], license_id="cc-zero")
    assert _dataset(hvd_category=[ADDRESSES], license_id="https://creativecommons.org/licenses/by/4.0/", name="adresser-2")


def test_a_distribution_without_a_licence_is_refused_when_ckanext_dcat_does_not_pass_on_the_datasets():
    with pytest.raises(ValidationError) as refused:
        _dataset(hvd_category=[ADDRESSES], license_id="cc-zero", resources=[dict(FILE, license="")])
    assert "own licence" in str(refused.value.error_dict["resources"])


@pytest.mark.ckan_config("ckanext.dcat.resource.inherit.license", "true")
def test_a_distribution_inherits_the_datasets_licence_and_the_export_maps_it_to_the_eu_licence(app):
    dataset = _dataset(hvd_category=[ADDRESSES], license_id="cc-zero", resources=[dict(FILE, license="")])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    distribution = next(graph.subjects(rdflib.RDF.type, DCAT.Distribution))
    licence = next(graph.objects(distribution, rdflib.namespace.DCTERMS.license))
    assert (licence, rdflib.namespace.SKOS.exactMatch,
            rdflib.URIRef("http://publications.europa.eu/resource/authority/licence/CC0")) in graph


def test_a_distribution_that_is_neither_an_api_nor_a_bulk_download_is_refused():
    """The HVD 3.0.1 shapes: a distribution has a data service or a download address, exactly one of them. A resource's url is
    exported as dcat:accessURL, which is neither."""
    with pytest.raises(ValidationError) as refused:
        _dataset(hvd_category=[ADDRESSES], resources=[dict(FILE, download_url="")])
    neither = str(refused.value.error_dict["resources"])
    # The fields are named as the portal's schema labels them (hvd_schema.yaml), so the editor knows which to fill in.
    assert "bulk download" in neither and '"Download URL"' in neither and '"Data service"' in neither
    # "not both" would mislead an editor who has filled in neither, with the address in CKAN's own URL field.
    assert "neither is filled in" in neither and "not both" not in neither and "does not count as a download address" in neither
    with pytest.raises(ValidationError) as refused:
        _dataset(hvd_category=[ADDRESSES], resources=[dict(FILE, access_services=[COMPLETE])])
    assert "not both" in str(refused.value.error_dict["resources"])


def test_the_distribution_rule_names_the_fields_in_general_words_without_a_schema_label(monkeypatch):
    from ckanext.hvd import validators

    monkeypatch.setattr(validators, "_resource_field_label", lambda dataset_type, field_name: "")
    with pytest.raises(ValidationError) as refused:
        _dataset(hvd_category=[ADDRESSES], resources=[dict(FILE, download_url="")])
    neither = str(refused.value.error_dict["resources"])
    assert "(a data service)" in neither and "(a download address)" in neither


@pytest.mark.ckan_config("ckan.locale_default", "en")
@pytest.mark.ckan_config("ckan.locales_offered", "en sv")
def test_the_distribution_rule_is_translated_with_the_labels_of_the_page_language(app):
    """A request in Swedish gets the text in Swedish, with the fields named as the schema labels them."""
    sysadmin = factories.SysadminWithToken()
    org = factories.Organization()
    answer = app.post("/sv/api/3/action/package_create", headers={"Authorization": sysadmin["token"]}, json={
        "name": "adresser", "title": "Adresser", "owner_org": org["id"], "hvd_category": [ADDRESSES],
        "resources": [dict(FILE, download_url="")]})
    assert answer.status_code == 409
    problem = str(answer.json["error"]["resources"])
    assert "inget av dem är ifyllt: fyll i det ena." in problem and '"Download URL"' in problem and '"Data service"' in problem
    assert "räknas inte som en nedladdningsadress" in problem and "inte båda" not in problem


def test_the_message_names_both_service_fields_once_each_and_an_uploaded_file(monkeypatch):
    from ckanext.hvd import validators

    labels = {"access_service_ids": "Services", "access_services": "Services", "download_url": "File"}
    monkeypatch.setattr(validators, "_resource_field_label", lambda dataset_type, field_name: labels[field_name])
    assert '("Services")' in validators.distribution_problem([], None, "")   # the same label once
    labels["access_services"] = "Service"
    assert '("Services" or "Service")' in validators.distribution_problem([], None, "")
    service = {"endpoint_url": ["https://example.org/api"], "title": "API"}
    both = validators.distribution_problem([service], None, "", "upload", "https://example.org/file.csv")
    assert both and "an uploaded file" in both and '"File"' not in both
    everything = validators.distribution_problem([service], None, "https://example.org/a.csv", "upload", "https://example.org/file.csv")
    assert '("File" and an uploaded file)' in everything


def test_a_bulk_download_whose_url_is_its_download_address_gets_that_as_its_access_address(app):
    """DCAT-AP requires dcat:accessURL; ckanext-dcat writes the url as accessURL only when it differs from download_url."""
    dataset = _dataset(hvd_category=[ADDRESSES])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    distribution = next(graph.subjects(rdflib.RDF.type, DCAT.Distribution))
    assert list(graph.objects(distribution, DCAT.accessURL)) == [rdflib.URIRef(FILE["download_url"])]


@pytest.mark.parametrize("empty", [
    {"title": "", "description": "", "endpoint_url": [], "endpoint_description": "", "documentation": "", "contact_email": "", "license": ""},
    {"title": " ", "description": "", "endpoint_url": [""], "endpoint_description": "", "documentation": "", "contact_email": "", "license": ""},
])
def test_an_empty_data_service_row_is_no_data_service_and_is_left_out_of_the_export(app, empty):
    """The form stores a row with every field blank when the editor fills in nothing; ckanext-dcat writes blank values as they are."""
    dataset = _dataset(hvd_category=[ADDRESSES], resources=[dict(FILE, access_services=[empty])])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    assert not list(graph.subjects(rdflib.RDF.type, DCAT.DataService))
    assert not list(graph.triples((None, DCAT.accessService, None)))
    assert not list(graph.triples((rdflib.URIRef(""), None, None)))


def _older_hvd(monkeypatch):
    """A dataset saved as an HVD before the stricter checks: CKAN's cc-by, files without a download address."""
    monkeypatch.setattr("ckanext.hvd.validators.licence_problems", lambda *args: [])
    monkeypatch.setattr("ckanext.hvd.validators.distribution_problem", lambda *args, **kwargs: None)
    old = _dataset(hvd_category=[ADDRESSES], license_id="cc-by",
                   resources=[dict(FILE, download_url=""), dict(FILE, name="Fil 2", download_url="")])
    monkeypatch.undo()
    return old


@pytest.mark.skipif(not toolkit.check_ckan_version(min_version="2.12"), reason="CKAN 2.10 and 2.11 validate every resource at each save")
def test_an_older_hvd_can_be_corrected_one_step_at_a_time(monkeypatch):
    """Each save checks what changes, so the editor can correct the dataset's licence and then each resource, instead of being refused
    for the rest."""
    old = _older_hvd(monkeypatch)
    sysadmin = factories.Sysadmin()
    context = {"user": sysadmin["name"]}
    with pytest.raises(ValidationError):   # the dataset's own licence is still checked when the dataset is saved
        helpers.call_action("package_patch", context=dict(context), id=old["id"], title="Ny titel", license_id="cc-nc")
    helpers.call_action("package_patch", context=dict(context), id=old["id"], license_id="cc-zero")
    first, second = old["resources"]
    helpers.call_action("resource_patch", context=dict(context), id=first["id"], download_url=FILE["download_url"])
    helpers.call_action("resource_patch", context=dict(context), id=second["id"], download_url=FILE["download_url"])
    with pytest.raises(ValidationError) as refused:   # but each resource that changes is checked
        helpers.call_action("resource_patch", context=dict(context), id=second["id"], download_url="")
    assert "bulk download" in str(refused.value)


def test_an_older_hvd_can_be_corrected_on_every_ckan_version_by_unmarking_it_first(monkeypatch):
    """CKAN 2.10 and 2.11 validate every resource at each save: the HVD mark is taken off, the dataset corrected, and the mark put back,
    when everything is checked."""
    old = _older_hvd(monkeypatch)
    context = {"user": factories.Sysadmin()["name"]}
    helpers.call_action("package_patch", context=dict(context), id=old["id"], hvd_category=[])
    first, second = helpers.call_action("package_show", id=old["id"])["resources"]
    helpers.call_action("resource_patch", context=dict(context), id=first["id"], download_url=FILE["download_url"])
    with pytest.raises(ValidationError) as refused:   # the mark back with a resource still incomplete
        helpers.call_action("package_patch", context=dict(context), id=old["id"], hvd_category=[ADDRESSES], license_id="cc-zero")
    assert "Resource 2" in str(refused.value)
    helpers.call_action("resource_patch", context=dict(context), id=second["id"], download_url=FILE["download_url"])
    helpers.call_action("package_patch", context=dict(context), id=old["id"], hvd_category=[ADDRESSES], license_id="cc-zero")


def test_an_uploaded_file_is_a_bulk_download_and_the_export_gives_its_address_as_the_download_address(app):
    dataset = _dataset(hvd_category=[ADDRESSES], resources=[dict(FILE, download_url="", url="adresser.csv", url_type="upload")])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    distribution = next(graph.subjects(rdflib.RDF.type, DCAT.Distribution))
    [download] = graph.objects(distribution, DCAT.downloadURL)
    assert str(download).endswith("/download/adresser.csv")


def test_a_data_service_with_its_own_uri_gets_its_documentation_page_and_contact_in_the_export(app):
    """ckanext-dcat marks only a blank-node service with access_service_ref; a service with a uri is its uri."""
    service = dict(COMPLETE, uri="https://example.org/api-service", contact_email="api@example.org")
    dataset = _with_service(service, hvd_category=[ADDRESSES])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    node = rdflib.URIRef("https://example.org/api-service")
    assert (node, rdflib.namespace.FOAF.page, rdflib.URIRef(COMPLETE["documentation"])) in graph
    contact = next(graph.objects(node, DCAT.contactPoint))
    assert (contact, rdflib.URIRef("http://www.w3.org/2006/vcard/ns#hasEmail"), rdflib.URIRef("mailto:api@example.org")) in graph


def test_an_empty_row_with_a_blank_uri_is_left_out_of_the_export(app):
    dataset = _dataset(hvd_category=[ADDRESSES], resources=[dict(FILE, access_services=[{"uri": " ", "title": ""}])])
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    assert not list(graph.subjects(rdflib.RDF.type, DCAT.DataService))


@pytest.mark.ckan_config("ckanext.dcat.resource.inherit.license", "true")
@pytest.mark.parametrize("licence", ["", "notspecified", "cc-by"])
def test_a_new_licence_on_an_hvd_is_checked_for_the_distributions_that_inherit_it(licence):
    """The distributions do not change, but what they are exported with does."""
    dataset = _dataset(hvd_category=[ADDRESSES], license_id="cc-zero", resources=[dict(FILE, license="")])
    with pytest.raises(ValidationError) as refused:
        helpers.call_action("package_patch", context={"user": factories.Sysadmin()["name"]}, id=dataset["id"], license_id=licence)
    assert "license_id" in refused.value.error_dict


@pytest.mark.ckan_config("ckanext.dcat.resource.inherit.license", "true")
def test_a_new_licence_is_not_refused_for_a_distribution_with_its_own():
    dataset = _dataset(hvd_category=[ADDRESSES], license_id="cc-zero")
    helpers.call_action("package_patch", context={"user": factories.Sysadmin()["name"]}, id=dataset["id"], license_id="notspecified")


def test_a_new_licence_is_not_checked_against_distributions_that_do_not_inherit_it(monkeypatch):
    """Without ckanext.dcat.resource.inherit.license a distribution is exported with its own licence only: the dataset's new one says
    nothing about it, and the dataset's own validator checks the new licence. The chained action alone, with CKAN's action stubbed."""
    from ckanext.hvd import actions
    monkeypatch.setattr("ckanext.hvd.validators.inherits_licence", lambda: True)
    dataset = _dataset(hvd_category=[ADDRESSES], license_id="cc-zero", resources=[dict(FILE, license="")])
    monkeypatch.setattr("ckanext.hvd.validators.inherits_licence", lambda: False)
    sysadmin = factories.Sysadmin()
    assert actions.package_update(lambda context, data_dict: "saved", {"user": sysadmin["name"]},
                                  dict(dataset, license_id="notspecified")) == "saved"


@pytest.mark.parametrize("service, missing", [
    (dict(COMPLETE, endpoint_url=[]), "endpoint address"),
    (dict(COMPLETE, endpoint_url=["intranet/api"]), "endpoint address"),
    (dict(COMPLETE, endpoint_description="See the OpenAPI file on the intranet"), "API description"),
])
def test_a_data_service_of_an_hvd_needs_an_endpoint_and_an_api_description_that_are_web_addresses(service, missing):
    """The shapes ask for dcat:endpointURL and dcat:endpointDescription as addresses (sh:nodeKind sh:IRI)."""
    with pytest.raises(ValidationError) as refused:
        _with_service(service, hvd_category=[ADDRESSES])
    assert missing in str(refused.value)
    # On the subfield, where the scheming form shows it.
    place = "endpoint_url" if missing == "endpoint address" else "endpoint_description"
    assert refused.value.error_dict["resources"][0]["access_services"][0][place], refused.value.error_dict


def test_an_unknown_category_is_named_also_when_a_dataset_becomes_an_hvd():
    # The other checks would find no licence and no download address too, but the unknown category is what to fix first.
    dataset = _dataset(license_id="", resources=[{"url": "https://example.org/a.csv", "name": "Fil"}])
    with pytest.raises(ValidationError) as refused:
        helpers.call_action("package_patch", context={"user": factories.Sysadmin()["name"]}, id=dataset["id"],
                            hvd_category=["http://example.org/nope"])
    assert "Unknown high-value dataset category" in str(refused.value)


def test_a_data_services_own_licence_that_is_not_cc0_or_cc_by_4_is_refused():
    with pytest.raises(ValidationError) as refused:
        _with_service(dict(COMPLETE, license="cc-by-4.0"), hvd_category=[ADDRESSES])
    assert "CC0 or CC BY 4.0" in str(refused.value.error_dict["resources"])


def test_a_download_address_that_is_no_web_address_is_refused():
    with pytest.raises(ValidationError) as refused:
        _dataset(hvd_category=[ADDRESSES], resources=[dict(FILE, download_url="se bifogad fil")])
    assert "http://" in str(refused.value.error_dict["resources"])


def test_a_false_in_the_configuration_file_survives_ckans_reset_of_editable_options(monkeypatch):
    from ckan.lib import app_globals
    from ckanext.hvd import settings

    # At start CKAN caches what the file says, then app_globals.reset() puts it back unless it is empty or false. A false bool would
    # come back as an empty value (the default, on), so the option is declared as text: "false" stays.
    monkeypatch.setitem(app_globals._CONFIG_CACHE, settings.PRECISE, "false")
    try:
        app_globals.reset()
        assert settings.precise_category_required() is False
    finally:
        monkeypatch.setitem(app_globals._CONFIG_CACHE, settings.PRECISE, "true")
        app_globals.reset()


def test_a_user_who_may_not_edit_the_dataset_learns_nothing_about_its_resources():
    """The extension reads the resources with ignore_auth for its checks, so CKAN's own check must come first: an outsider gets
    "not authorised", not the messages about the private dataset's data service."""
    dataset = _with_service({"title": "Intern tjänst", "endpoint_url": ["https://example.org/api"]}, private=True)
    outsider = factories.User()
    with pytest.raises(NotAuthorized):
        helpers.call_action("package_update", context={"user": outsider["name"], "ignore_auth": False},
                            id=dataset["id"], name=dataset["name"], hvd_category=[ADDRESSES])


def _editor_dataset(**fields):
    """A dataset in an organisation where the user is an editor, not a sysadmin (CKAN's own authorisation runs)."""
    editor = factories.User()
    org = factories.Organization(users=[{"name": editor["name"], "capacity": "editor"}])
    dataset = helpers.call_action("package_create", context={"user": editor["name"], "ignore_auth": False}, name="redaktor",
                                  title="Redaktör", owner_org=org["id"], **fields)
    return editor, org, dataset


def test_an_editor_may_update_by_name_alone_also_an_hvd():
    editor, org, dataset = _editor_dataset(resources=[dict(FILE)])
    context = {"user": editor["name"], "ignore_auth": False}
    helpers.call_action("package_update", context=dict(context), name=dataset["name"], owner_org=org["id"], title="Ny titel")
    updated = helpers.call_action("package_update", context=dict(context), name=dataset["name"], owner_org=org["id"],
                                  hvd_category=[ADDRESSES])
    assert updated["hvd_category"] == [GEOSPATIAL, ADDRESSES]


def test_with_ignore_auth_the_hvd_checks_still_run():
    dataset = _with_service({"title": "API", "endpoint_url": ["https://example.org/api"]})
    with pytest.raises(ValidationError) as error:
        helpers.call_action("package_update", context={"user": "", "ignore_auth": True}, id=dataset["id"], name=dataset["name"],
                            owner_org=dataset["owner_org"], hvd_category=[ADDRESSES])
    assert "API description" in str(error.value)
