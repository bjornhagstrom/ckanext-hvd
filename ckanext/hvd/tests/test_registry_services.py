"""A high-value dataset whose data services come from the registry (ckanext-data-service-registry, an optional dependency): they are
checked when saved, and the export has the same HVD marks as for an embedded service."""
import uuid

import pytest
import rdflib
from ckan.logic import ValidationError
from ckan.tests import factories, helpers
from rdflib.namespace import DCAT, DCTERMS, FOAF, RDF

pytest.importorskip("ckanext.data_service_registry")

from ckanext.hvd import validation, validators  # noqa: E402

try:
    import pyshacl
except ImportError:
    pyshacl = None
needs_pyshacl = pytest.mark.skipif(pyshacl is None, reason="pyshacl is not installed")

ADDRESSES = "http://data.europa.eu/bna/c_c3de25e4"
DCATAP = rdflib.Namespace("http://data.europa.eu/r5r/")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.ckan_config("ckan.plugins", "hvd data_service_registry scheming_datasets dcat"),
    pytest.mark.ckan_config("scheming.dataset_schemas", "ckanext.hvd.tests.fixtures:hvd_registry_schema.yaml"),
    pytest.mark.ckan_config("scheming.presets",
                            "ckanext.scheming:presets.json ckanext.hvd:presets.json ckanext.data_service_registry:presets.json"),
    pytest.mark.ckan_config("ckanext.dcat.rdf.profiles", "euro_dcat_ap_3 data_service_registry_dcat hvd"),
    pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index", "registry_db"),
]

COMPLETE = {"title": "Adress-API", "endpoint_url": "https://example.org/api", "endpoint_description": "https://example.org/openapi.json",
            "documentation": "https://example.org/docs", "contact_email": "api@example.org"}


@pytest.fixture
def registry_db(clean_db, migrate_db_for):
    migrate_db_for("data_service_registry")


def _service(**fields):
    return helpers.call_action("data_service_create", context={"user": factories.User()["name"]}, **dict(COMPLETE, **fields))


def _dataset(service_ids, hvd=True, licence="https://creativecommons.org/licenses/by/4.0/", **fields):
    sysadmin = factories.Sysadmin()
    org = factories.Organization()
    data = dict(name="reg-" + uuid.uuid4().hex[:8], title="Adresser", notes="Alla adresser.", owner_org=org["id"],
                contact_name="Kontakt", contact_email="kontakt@example.org", license_id="https://creativecommons.org/licenses/by/4.0/",
                resources=[{"url": "https://example.org/api", "name": "API", "license": licence,
                            "access_service_ids": service_ids}])
    if hvd:
        data["hvd_category"] = [ADDRESSES]
    data.update(fields)
    return helpers.call_action("package_create", context={"user": sysadmin["name"]}, **data)


def test_a_complete_registry_service_is_accepted_for_an_hvd():
    assert _dataset([_service()["id"]])["name"]


@pytest.mark.parametrize("missing", ["title", "endpoint_description", "documentation"])
def test_an_incomplete_registry_service_is_refused_for_an_hvd_and_names_the_service(missing):
    service = _service(**{missing: ""}) if missing != "title" else None
    if service is None:   # the registry itself requires a title, so an empty one is made by changing the row
        service = _service()
        import ckan.model as ckan_model
        from ckanext.data_service_registry import model as registry

        item = registry.get(service["id"])
        item.title = ""
        ckan_model.Session.commit()
    with pytest.raises(ValidationError) as refused:
        _dataset([service["id"]])
    text = str(refused.value)
    assert "in the registry needs" in text and "access_service_ids" in text, text


def test_the_same_service_is_fine_for_a_dataset_that_is_not_an_hvd():
    assert _dataset([_service(documentation="")["id"]], hvd=False)["name"]


def test_a_dataset_that_becomes_an_hvd_is_checked_although_its_resources_did_not_change():
    dataset = _dataset([_service(documentation="")["id"]], hvd=False)
    with pytest.raises(ValidationError) as refused:
        helpers.call_action("package_patch", context={"user": factories.Sysadmin()["name"]}, id=dataset["id"], hvd_category=[ADDRESSES])
    assert "in the registry needs" in str(refused.value)


def test_a_resource_without_registry_services_and_an_unknown_id_are_left_to_the_registry_validator():
    assert _dataset([], resources=[{"url": "https://example.org/a.csv", "name": "Fil", "download_url": "https://example.org/a.csv",
                                    "license": "https://creativecommons.org/licenses/by/4.0/"}])["name"]
    with pytest.raises(ValidationError):
        _dataset(["00000000-0000-0000-0000-000000000000"])


def test_the_helper_reads_every_form_of_the_stored_value():
    service = _service()
    for value in ([service["id"]], '["%s"]' % service["id"], service["id"]):
        assert [item["id"] for item in validators.registry_services(value)] == [service["id"]]
    assert validators.registry_services(None) == [] and validators.registry_services("nope") == []


def test_the_package_problems_of_a_package_dict_include_the_registry_services():
    service = _service(endpoint_description="")
    problems = validators.package_problems({"hvd_category": [ADDRESSES], "resources": [
        {"access_service_ids": '["%s"]' % service["id"], "license": "https://creativecommons.org/licenses/by/4.0/"}]})
    assert len(problems) == 1 and problems[0].startswith("Resource 1:") and "Adress-API" in problems[0]


def _graph(app, dataset):
    graph = rdflib.Graph()
    graph.parse(data=app.get("/dataset/%s.ttl" % dataset["name"]).body, format="turtle")
    services = set(graph.subjects(rdflib.RDF.type, rdflib.URIRef("http://www.w3.org/ns/dcat#DataService")))
    for subject, predicate, value in list(graph):   # language tags, which a plain-text schema cannot give (not for a data service: the registry's profile tags it)
        if subject not in services and predicate in (DCTERMS.title, DCTERMS.description) and isinstance(value, rdflib.Literal) and not value.language:
            graph.remove((subject, predicate, value))
            graph.add((subject, predicate, rdflib.Literal(str(value), lang="sv")))
    return graph


def test_the_export_gives_a_registry_service_the_hvd_marks(app):
    dataset = _dataset([_service()["id"]])
    graph = _graph(app, dataset)
    service = next(graph.subjects(RDF.type, DCAT.DataService))
    assert (service, DCATAP.applicableLegislation, rdflib.URIRef("http://data.europa.eu/eli/reg_impl/2023/138/oj")) in graph
    assert (service, DCATAP.hvdCategory, rdflib.URIRef(ADDRESSES)) in graph
    assert (None, DCAT.accessService, service) in graph
    assert len(list(graph.objects(service, DCAT.servesDataset))) == 1
    assert list(graph.objects(service, DCAT.contactPoint))
    assert list(graph.objects(service, FOAF.page))


def test_a_service_without_its_own_contact_gets_the_datasets(app):
    graph = _graph(app, _dataset([_service(contact_email="")["id"]]))
    service = next(graph.subjects(RDF.type, DCAT.DataService))
    dataset = next(graph.subjects(RDF.type, DCAT.Dataset))
    assert set(graph.objects(service, DCAT.contactPoint)) == set(graph.objects(dataset, DCAT.contactPoint)) != set()


@needs_pyshacl
def test_the_check_of_the_export_is_green_for_a_complete_registry_service(app):
    eu_licence = "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"   # the shapes want EU's licence (a catalogue maps its own licences to it)
    result = validation.validate_graph(_graph(app, _dataset([_service()["id"]], licence=eu_licence)))
    assert result["conforms"], result["violations"]
