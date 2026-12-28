from ckanext.dcat.profiles import DCATAP
from rdflib import Graph, Literal, URIRef
from rdflib import BNode
from rdflib.namespace import DCAT, DCTERMS, RDF, SKOS

from ckanext.hvd.profiles import HVDProfile

ELI = URIRef("http://data.europa.eu/eli/reg_impl/2023/138/oj")
GEOSPATIAL = "http://data.europa.eu/bna/c_ac64a52d"
ADMIN_UNITS = "http://data.europa.eu/bna/c_9427236f"


def _graph():
    g = Graph()
    dataset = URIRef("https://example.org/dataset/1")
    distribution = URIRef("https://example.org/dataset/1/resource/1")
    g.add((dataset, DCTERMS.title, Literal("Adresser")))
    g.add((dataset, DCAT.distribution, distribution))
    return g, dataset, distribution


def test_an_hvd_gets_the_regulation_on_the_dataset_and_every_distribution():
    g, dataset, distribution = _graph()
    HVDProfile(g).graph_from_dataset({"hvd_category": [GEOSPATIAL, ADMIN_UNITS]}, dataset)
    assert (dataset, DCATAP.applicableLegislation, ELI) in g
    assert (distribution, DCATAP.applicableLegislation, ELI) in g
    # HVD 3.0.1: the most precise category only; the field also holds the category above it
    assert {str(o) for o in g.objects(dataset, DCATAP.hvdCategory)} == {ADMIN_UNITS}


def test_the_parent_category_that_ckanext_dcat_wrote_is_removed_but_unrelated_categories_stay():
    g, dataset, _ = _graph()
    g.add((dataset, DCATAP.hvdCategory, URIRef(GEOSPATIAL)))   # what ckanext-dcat writes from the field
    HVDProfile(g).graph_from_dataset({"hvd_category": [GEOSPATIAL, ADMIN_UNITS]}, dataset)
    assert {str(o) for o in g.objects(dataset, DCATAP.hvdCategory)} == {ADMIN_UNITS}
    other = "http://data.europa.eu/bna/c_164e0bf5"
    from ckanext.hvd import vocabulary
    assert vocabulary.get(other) and other not in vocabulary.ancestors(ADMIN_UNITS)
    g, dataset, _ = _graph()
    HVDProfile(g).graph_from_dataset({"hvd_category": [ADMIN_UNITS, other]}, dataset)
    assert {str(o) for o in g.objects(dataset, DCATAP.hvdCategory)} == {ADMIN_UNITS, other}


def test_a_stored_json_list_works_too():
    g, dataset, _ = _graph()
    HVDProfile(g).graph_from_dataset({"hvd_category": '["%s"]' % GEOSPATIAL}, dataset)
    assert (dataset, DCATAP.hvdCategory, URIRef(GEOSPATIAL)) in g


def test_a_dataset_that_is_not_an_hvd_gets_nothing():
    g, dataset, distribution = _graph()
    before = len(g)
    HVDProfile(g).graph_from_dataset({"title": "x"}, dataset)
    HVDProfile(g).graph_from_dataset({"hvd_category": []}, dataset)
    HVDProfile(g).graph_from_dataset({"hvd_category": ["http://example.org/unknown"]}, dataset)
    assert len(g) == before


def _with_service(contact=True):
    g, dataset, distribution = _graph()
    service = URIRef("https://example.org/service/1")
    g.add((distribution, DCAT.accessService, service))
    if contact:
        g.add((dataset, DCAT.contactPoint, URIRef("https://example.org/contact/1")))
    return g, dataset, service


def test_a_data_service_of_an_hvd_gets_legislation_category_dataset_and_contact():
    g, dataset, service = _with_service()
    HVDProfile(g).graph_from_dataset({"hvd_category": [GEOSPATIAL]}, dataset)
    assert (service, DCATAP.applicableLegislation, ELI) in g
    assert (service, DCATAP.hvdCategory, URIRef(GEOSPATIAL)) in g
    assert (service, DCAT.servesDataset, dataset) in g
    assert (service, DCAT.contactPoint, URIRef("https://example.org/contact/1")) in g


def test_a_service_keeps_what_the_editor_gave_it():
    g, dataset, service = _with_service()
    other, own = URIRef("https://example.org/dataset/2"), URIRef("https://example.org/contact/2")
    g.add((service, DCAT.servesDataset, other))
    g.add((service, DCAT.contactPoint, own))
    HVDProfile(g).graph_from_dataset({"hvd_category": [GEOSPATIAL]}, dataset)
    assert set(g.objects(service, DCAT.servesDataset)) == {other, dataset}   # the editor's, and this one, which it serves too
    assert list(g.objects(service, DCAT.contactPoint)) == [own]


def test_a_service_of_a_dataset_that_is_not_an_hvd_gets_nothing():
    g, dataset, service = _with_service()
    before = set(g)
    HVDProfile(g).graph_from_dataset({"title": "x"}, dataset)
    assert set(g) == before


def test_a_licence_that_already_has_a_mapping_gets_no_second_one():
    """The shapes allow one skos:exactMatch on a licence."""
    g, dataset, distribution = _graph()
    licence = URIRef("https://creativecommons.org/licenses/by/4.0/")
    g.add((distribution, DCTERMS.license, licence))
    g.add((licence, SKOS.exactMatch, URIRef("https://example.org/licences/cc-by-4")))
    HVDProfile(g).graph_from_dataset({"hvd_category": [ADMIN_UNITS]}, dataset)
    assert list(g.objects(licence, SKOS.exactMatch)) == [URIRef("https://example.org/licences/cc-by-4")]


def test_a_data_service_with_only_blank_values_is_left_out_but_one_with_something_in_it_stays():
    """A graph from another profile, without ckanext-dcat's mark on the rows: the graph decides."""
    g, dataset, distribution = _graph()
    blank, other = BNode(), BNode()
    for service in (blank, other):
        g.add((distribution, DCAT.accessService, service))
        g.add((service, RDF.type, DCAT.DataService))
    g.add((blank, DCTERMS.title, Literal(" ")))
    g.add((blank, DCAT.endpointURL, Literal("")))
    g.add((other, DCTERMS.title, Literal("API")))
    HVDProfile(g).graph_from_dataset({"hvd_category": [ADMIN_UNITS]}, dataset)
    assert list(g.objects(distribution, DCAT.accessService)) == [other]
    assert not list(g.triples((blank, None, None)))


def test_an_upload_gets_its_download_address_only_on_a_distribution_of_the_dataset():
    g, dataset, distribution = _graph()
    upload = {"url_type": "upload", "url": "https://example.org/dataset/1/resource/1/download/a.csv"}
    stray = URIRef("https://example.org/somewhere/else")
    HVDProfile(g).graph_from_dataset({"hvd_category": [GEOSPATIAL], "resources": [
        dict(upload, uri=str(distribution)), dict(upload, uri=str(stray))]}, dataset)
    assert (distribution, DCAT.downloadURL, URIRef(upload["url"])) in g
    assert (stray, None, None) not in g


def test_a_data_service_shared_by_two_hvds_serves_both():
    """The catalogue export puts every dataset in one graph: a service that two datasets share serves each of them."""
    g, first, service = _with_service()
    second = URIRef("https://example.org/dataset/2")
    distribution = URIRef("https://example.org/dataset/2/resource/1")
    g.add((second, DCAT.distribution, distribution))
    g.add((distribution, DCAT.accessService, service))
    profile = HVDProfile(g)
    profile.graph_from_dataset({"hvd_category": [GEOSPATIAL]}, first)
    profile.graph_from_dataset({"hvd_category": [GEOSPATIAL]}, second)
    assert set(g.objects(service, DCAT.servesDataset)) == {first, second}


def test_a_blank_endpoint_is_left_out_of_an_hvds_export():
    """ckanext-dcat writes a blank item of endpoint_url as an empty text, which the shapes refuse: it is no endpoint."""
    g, dataset, service = _with_service()
    g.add((service, DCAT.endpointURL, URIRef("https://example.org/api")))
    g.add((service, DCAT.endpointURL, Literal("")))
    g.add((service, DCAT.endpointURL, Literal(" ")))
    HVDProfile(g).graph_from_dataset({"hvd_category": [GEOSPATIAL]}, dataset)
    assert list(g.objects(service, DCAT.endpointURL)) == [URIRef("https://example.org/api")]
