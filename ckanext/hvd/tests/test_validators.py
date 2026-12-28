import pytest
from ckan.lib.navl.dictization_functions import StopOnError

from ckanext.hvd import helpers, vocabulary
from ckanext.hvd.validators import as_list, hvd_category, normalise

GEOSPATIAL = "http://data.europa.eu/bna/c_ac64a52d"
ADMIN_UNITS = "http://data.europa.eu/bna/c_9427236f"
ADDRESSES = "http://data.europa.eu/bna/c_c3de25e4"
MOBILITY = "http://data.europa.eu/bna/c_b79e35eb"
WATERWAYS = "http://data.europa.eu/bna/c_b151a0ba"


def _run(value):
    key = ("hvd_category",)
    data, errors = {key: value}, {key: []}
    try:
        hvd_category(key, data, errors, {})
    except StopOnError:
        pass
    return data, errors[key]


def test_values_in_every_form_become_a_list():
    assert as_list(None) == [] and as_list("") == []
    assert as_list("a, b") == ["a", "b"]
    assert as_list('["a", "b"]') == ["a", "b"]
    assert as_list(["a", " ", "b"]) == ["a", "b"]
    assert as_list("a") == ["a"]


def test_choosing_a_dataset_adds_its_category():
    data, errors = _run([ADMIN_UNITS])
    assert errors == [] and data[("hvd_category",)] == [GEOSPATIAL, ADMIN_UNITS]


def test_a_sub_dataset_adds_both_its_parents_in_eu_order():
    sub = next(c["uri"] for c in vocabulary.concepts() if len(c["order"]) == 6)
    assert normalise([sub]) == [MOBILITY, WATERWAYS, sub]


def test_repeats_and_order_do_not_matter():
    assert normalise([ADDRESSES, GEOSPATIAL, ADMIN_UNITS, ADMIN_UNITS]) == [GEOSPATIAL, ADMIN_UNITS, ADDRESSES]


def test_a_category_alone_is_refused_when_it_has_datasets_under_it():
    data, errors = _run([GEOSPATIAL])
    assert data[("hvd_category",)] == [GEOSPATIAL]
    assert len(errors) == 1 and "most precise category" in errors[0]


def test_a_dataset_under_the_category_is_enough():
    assert _run([ADMIN_UNITS])[1] == []


def test_a_dataset_with_datasets_under_it_is_refused_alone():
    data, errors = _run([WATERWAYS])
    assert data[("hvd_category",)] == [MOBILITY, WATERWAYS]
    assert len(errors) == 1 and "most precise category" in errors[0]


def test_a_sub_dataset_is_enough():
    sub = next(c["uri"] for c in vocabulary.concepts() if len(c["order"]) == 6)
    assert _run([sub])[1] == []


@pytest.mark.parametrize("hidden", ["0602", "06020 06021 06022"])
def test_hiding_datasets_in_the_form_does_not_make_the_one_above_them_precise(hidden, monkeypatch):
    monkeypatch.setattr("ckanext.hvd.vocabulary.hidden_orders", lambda: tuple(hidden.split()))
    errors = _run([WATERWAYS])[1]   # the HVD 3.0.1 shapes judge the vocabulary, not the form
    assert len(errors) == 1 and "most precise category" in errors[0]


def test_the_requirement_can_be_switched_off(monkeypatch):
    monkeypatch.setattr("ckanext.hvd.settings.precise_category_required", lambda: False)
    assert _run([GEOSPATIAL])[1] == []



def test_the_option_reads_true_and_false_in_every_form(monkeypatch):
    from ckanext.hvd import settings

    for value, expected in ((None, True), ("", True), (True, True), ("true", True), ("on", True), (False, False), ("false", False), ("Off", False)):
        monkeypatch.setattr(settings.toolkit, "config", {settings.PRECISE: value} if value is not None else {})
        assert settings.precise_category_required() is expected, value


CC_BY = "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"
CC0 = "http://publications.europa.eu/resource/authority/licence/CC0"


@pytest.mark.parametrize("value, expected", [
    (CC_BY, CC_BY), (CC0, CC0),
    ("https://creativecommons.org/licenses/by/4.0/", CC_BY), ("http://creativecommons.org/licenses/by/4.0", CC_BY),
    ("https://creativecommons.org/licenses/by/4.0/legalcode.sv", CC_BY), ("https://creativecommons.org/licenses/by/4.0/deed.en", CC_BY),
    ("https://creativecommons.org/publicdomain/zero/1.0/", CC0), ("http://www.opendefinition.org/licenses/cc-zero", CC0),
    ("http://www.opendefinition.org/licenses/cc-by", None),   # CKAN's own cc-by: every version of CC BY
    ("https://creativecommons.org/licenses/by-sa/4.0/", None), ("https://creativecommons.org/licenses/by-nc/4.0/", None),
    ("https://creativecommons.org/licenses/by/3.0/", None), ("http://publications.europa.eu/resource/authority/licence/CC_BYNC_4_0", None),
    ("https://creativecommons.org/licenses/by/4.0/evil", None), ("https://example.org/?https://creativecommons.org/licenses/by/4.0/", None),
    ("https://spdx.org/licenses/CC-BY-4.0", CC_BY), ("https://spdx.org/licenses/CC0-1.0.html", CC0),
    ("https://creativecommons.org/licenses/by/4.0/deed.nonsens_123", None), ("https://creativecommons.org/licenses/by/4.0/deed.en/", None),
    ("cc-by-4.0", None), ("CC0-1.0", None), ("", None), (None, None),   # not an address: ckanext-dcat writes it as text
])
def test_the_eu_licence_of_an_exported_licence_address(value, expected):
    from ckanext.hvd.validators import eu_licence
    assert eu_licence(value) == expected


def test_a_licence_id_is_judged_by_the_address_ckans_licence_list_gives_it():
    from ckanext.hvd.validators import licence_allowed
    assert licence_allowed("cc-zero")
    assert licence_allowed("https://creativecommons.org/licenses/by/4.0/")
    for value in ("cc-by", "cc-nc", "odc-odbl", "notspecified", "CC-BY-4.0"):
        assert not licence_allowed(value), value


def _licence_errors(hvd, fields):
    from ckanext.hvd.validators import hvd_licence
    data = {("hvd_category",): hvd, **fields}
    errors = {}
    hvd_licence(("hvd_category",), data, errors, {})
    return errors


def test_the_licence_validator_judges_the_dataset_and_what_each_distribution_is_exported_with_but_only_for_an_hvd():
    assert _licence_errors([GEOSPATIAL], {("license_id",): "cc-zero", ("resources", 0, "license"): CC_BY}) == {}
    assert ("license_id",) in _licence_errors([GEOSPATIAL], {("license_id",): "cc-by", ("resources", 0, "license"): CC_BY})
    assert ("resources", 1, "license") in _licence_errors([GEOSPATIAL], {("license_id",): "cc-zero", ("resources", 1, "license"): "cc-nc"})
    assert ("resources", 0, "license") in _licence_errors([GEOSPATIAL], {("resources", 0, "license"): "cc-by-4.0"})
    assert _licence_errors([], {("license_id",): "cc-nc", ("resources", 0, "license"): ""}) == {}


def test_the_datasets_licence_and_a_distributions_get_their_own_messages():
    dataset = _licence_errors([GEOSPATIAL], {("license_id",): "cc-by", ("resources", 0, "license"): CC_BY})[("license_id",)][0]
    resource = _licence_errors([GEOSPATIAL], {("license_id",): "cc-zero", ("resources", 0, "license"): "cc-nc"})[("resources", 0, "license")][0]
    assert "which version" in dataset and "address" in resource and dataset != resource


def test_the_datasets_licence_message_names_the_licences_on_the_portal_that_can_be_used():
    """CKAN's own list has cc-zero, and nothing for CC BY 4.0: cc-by is opendefinition.org's page for every version."""
    other = _licence_errors([GEOSPATIAL], {("license_id",): "odc-odbl", ("resources", 0, "license"): CC_BY})[("license_id",)][0]
    unversioned = _licence_errors([GEOSPATIAL], {("license_id",): "cc-by", ("resources", 0, "license"): CC_BY})[("license_id",)][0]
    assert "is neither" in other and "cc-by" not in other.replace("'odc-odbl'", "")
    assert "which version" in unversioned
    assert other.endswith("can be used: Creative Commons CCZero (cc-zero).") and unversioned.endswith("(cc-zero).")
    unknown = _licence_errors([GEOSPATIAL], {("license_id",): "CC-BY-4.0", ("resources", 0, "license"): CC_BY})[("license_id",)][0]
    assert "not an address" in unknown and "is neither" not in unknown


def test_the_datasets_licence_message_says_what_to_do_when_no_licence_on_the_portal_can_be_used(monkeypatch):
    from ckanext.hvd import validators
    monkeypatch.setattr(validators, "allowed_licences", lambda: [])
    message = _licence_errors([GEOSPATIAL], {("license_id",): "odc-odbl", ("resources", 0, "license"): CC_BY})[("license_id",)][0]
    assert "No licence in this portal's list can be used" in message and "Licences on this portal" not in message


def test_a_distribution_without_a_licence_needs_one_unless_ckanext_dcat_passes_on_the_datasets(monkeypatch):
    from ckanext.hvd import validators
    errors = _licence_errors([GEOSPATIAL], {("license_id",): "cc-zero", ("resources", 0, "license"): ""})
    assert "own licence" in errors[("resources", 0, "license")][0]
    monkeypatch.setattr(validators.toolkit, "config", {validators.DCAT_INHERIT_LICENCE: "true"})
    assert _licence_errors([GEOSPATIAL], {("license_id",): "cc-zero", ("resources", 0, "license"): ""}) == {}
    # passed on, a licence that is not CC0 or CC BY 4.0 is reported once, on the dataset
    assert list(_licence_errors([GEOSPATIAL], {("license_id",): "cc-by", ("resources", 0, "license"): ""})) == [("license_id",)]
    # nothing to pass on
    assert ("resources", 0, "license") in _licence_errors([GEOSPATIAL], {("resources", 0, "license"): ""})
    # CKAN's "License not specified" is no licence: not refused on the dataset, but nothing to pass on either
    errors = _licence_errors([GEOSPATIAL], {("license_id",): "notspecified", ("resources", 0, "license"): ""})
    assert list(errors) == [("resources", 0, "license")]


EMPTY_ROW = {"title": "", "description": "", "endpoint_url": [], "endpoint_description": "", "documentation": "", "license": ""}


def test_an_empty_data_service_row_is_no_data_service():
    from ckanext.hvd.validators import empty_service, service_problems
    assert empty_service(EMPTY_ROW) and service_problems(EMPTY_ROW) == []
    assert empty_service(dict(EMPTY_ROW, access_service_ref="N1234", endpoint_url=[""]))   # ckanext-dcat's own key says nothing
    assert not empty_service(dict(EMPTY_ROW, endpoint_url=["https://example.org/api"]))
    assert empty_service(dict(EMPTY_ROW, title=" ", endpoint_url=[" "]))
    assert not empty_service(dict(EMPTY_ROW, uri="https://example.org/service"))   # the editor's own address for the service
    assert service_problems(dict(EMPTY_ROW, title="API"))


def test_a_distribution_is_an_api_or_a_bulk_download_not_both_and_not_neither():
    from ckanext.hvd.validators import distribution_problem
    service = {"title": "API", "endpoint_url": ["https://example.org/api"]}
    assert distribution_problem([service], None, "") is None
    assert distribution_problem([], None, "https://example.org/a.csv") is None
    assert distribution_problem([EMPTY_ROW], None, "https://example.org/a.csv") is None
    assert distribution_problem([], None, "")
    assert distribution_problem([EMPTY_ROW], None, "")
    assert distribution_problem([service], None, "https://example.org/a.csv")
    assert distribution_problem([], None, "", "upload", "https://example.org/file.csv") is None   # an uploaded file is a bulk download
    assert distribution_problem([], None, "", "upload", "")   # not without its address
    # Without ckanext-scheming's helpers the fields are named in general words.
    assert "a data service" in distribution_problem([], None, "") and "a download address" in distribution_problem([], None, "")
    assert distribution_problem([service], None, "", "upload", "https://example.org/file.csv")
    assert "does not count" not in distribution_problem([], None, "")   # only when there is an address in the resource's url
    assert 'The address in "URL" does not count' in distribution_problem([], None, "", "", "https://example.org/a.csv")
    assert "not both" in distribution_problem([service], None, "https://example.org/a.csv")
    assert "download address" in distribution_problem([], None, "se bifogad fil")


def test_a_data_services_own_licence_must_be_cc0_or_cc_by_4_given_as_an_address():
    from ckanext.hvd.validators import service_problems
    complete = {"title": "API", "endpoint_url": ["https://example.org/api"], "endpoint_description": "https://example.org/openapi.json",
                "documentation": "https://example.org/doc"}
    assert service_problems(dict(complete, license=CC_BY)) == []
    assert [field for field, _text in service_problems(dict(complete, license="cc-by-4.0"))] == ["license"]


def test_the_package_problems_of_a_package_dict():
    from ckanext.hvd.validators import package_problems
    file = {"url": "https://example.org/a.csv", "download_url": "https://example.org/a.csv", "license": CC_BY}
    assert package_problems({"hvd_category": [ADDRESSES], "license_id": "cc-zero", "resources": [file]}) == []
    assert package_problems({"hvd_category": [ADDRESSES], "resources": [dict(file, access_services='[%s]' % "{}")]}) == []
    problems = package_problems({"hvd_category": [ADDRESSES], "license_id": "cc-by", "resources": [dict(file, download_url="")]})
    assert len(problems) == 2 and problems[1].startswith("Resource 1:"), problems


def test_nothing_chosen_is_not_an_hvd():
    data, errors = _run([])
    assert ("hvd_category",) not in data and errors == []
    assert ("hvd_category",) not in _run("")[0]


def test_an_unknown_value_is_an_error_and_names_it():
    data, errors = _run(["http://example.org/nope"])
    assert len(errors) == 1 and "http://example.org/nope" in errors[0]


def test_the_display_groups_datasets_under_their_category():
    tree = helpers.hvd_display([ADDRESSES, GEOSPATIAL])
    assert [(node["uri"], [i["uri"] for i in node["children"]]) for node in tree] == [(GEOSPATIAL, [ADDRESSES])]


def test_the_common_findings_get_a_text_and_the_rest_keep_the_shapes_english():
    from ckanext.hvd.validation import friendly

    sh = "http://www.w3.org/ns/shacl#"
    assert friendly("http://www.w3.org/ns/dcat#contactPoint", sh + "MinCountConstraintComponent", "Less than 1 values") == "A contact point is missing."
    assert friendly("http://xmlns.com/foaf/0.1/page", sh + "MinCountConstraintComponent", "x") == "A documentation page is missing."
    assert friendly("http://purl.org/dc/terms/title", sh + "DatatypeConstraintComponent",
                    "Value is not Literal with datatype rdf:langString") == "The text has no language tag."
    assert friendly("http://example.org/odd", sh + "MinCountConstraintComponent", "Less than 1 values") == "Less than 1 values"


def test_addresses_that_rdflib_cannot_write_are_not_accepted():
    from ckanext.hvd.validators import email_address, web_address

    assert email_address("api@example.org") and email_address("mailto:api@example.org")
    assert not email_address("Kundtjänst") and not email_address("kontakt api@x.se") and not email_address("a@b@c.se")
    assert web_address("https://example.org/doc") and not web_address("https://example.org/a b") and not web_address("se wiki")


def test_licence_and_language_findings_get_a_text():
    from ckanext.hvd.validation import friendly

    sh = "http://www.w3.org/ns/shacl#"
    composite = "Node <x> must conform to one or more shapes in [ sh:path dct:license ] , [ sh:path dct:rights ]"
    assert friendly(None, sh + "OrConstraintComponent", composite) == "A licence or a rights statement is missing."
    mapping = ('Node <http://www.opendefinition.org/licenses/cc-by> must conform to one or more shapes in [ sh:minCount Literal("1") ; '
               'sh:path skos:exactMatch ] , [ sh:minCount Literal("1") ; sh:path owl:sameAs ]')
    assert friendly(None, sh + "OrConstraintComponent", mapping).startswith("The licence is not tied to one of the EU's licence addresses")
    other = "Node <http://example.org/x> must conform to exactly one shape in [ sh:path dcat:theme ] , [ sh:path dcat:keyword ]"
    assert friendly(None, sh + "XoneConstraintComponent", other).startswith("This part does not meet a rule")
    blank = "Node [ rdf:type vcard:Organization ] must conform to one or more shapes in [ sh:path vcard:hasEmail ] , [ sh:path vcard:hasURL ]"
    assert friendly(None, sh + "OrConstraintComponent", blank) == "The contact point needs an e-mail address or a web address."
    literal = 'Node Literal("x") must conform to exactly one shape in [ sh:path dcat:theme ]'
    assert friendly(None, sh + "XoneConstraintComponent", literal).startswith("This part does not meet a rule")
    assert friendly("http://purl.org/dc/terms/title", sh + "AndConstraintComponent",
                    'Value does not conform to shape MinCount 1: [ sh:languageIn ( Literal("en") ) ]').startswith("An English version")


def test_api_and_distribution_findings_get_a_text():
    from ckanext.hvd.validation import friendly

    sh = "http://www.w3.org/ns/shacl#"
    api = "Less than 1 values on <x>->[ sh:alternativePath ( [ sh:inversePath dcat:servesDataset ] ( dcat:distribution dcat:accessService ) ) ]"
    assert friendly("n1", sh + "MinCountConstraintComponent", api) == "A high-value dataset must be available through an API (a data service)."
    licence = "Node <d> must conform to one or more shapes in [ sh:path [ sh:inversePath dcat:servesDataset ] ] , ( dcat:distribution dcat:accessService )"
    assert "CC0 or CC BY 4.0" in friendly(None, sh + "OrConstraintComponent", licence)
    assert friendly("hvdCategory", sh + "NodeConstraintComponent", "Value does not conform to Shape :HVDCategoryRestriction.").startswith("Use the most precise category")
    one = "Node <d> must conform to exactly one shape in [ sh:path dcat:accessService ] , [ sh:path dcat:downloadURL ]"
    assert "not both" in friendly(None, sh + "XoneConstraintComponent", one)


def test_category_labels_follow_the_language_and_the_order():
    assert helpers.hvd_category_labels([GEOSPATIAL], "sv") == ["Geospatiala data"]
    assert helpers.hvd_category_labels([GEOSPATIAL], "en") == [vocabulary.label(GEOSPATIAL, "en")]
    assert helpers.hvd_category_labels([GEOSPATIAL], "sv") != helpers.hvd_category_labels([GEOSPATIAL], "en")
    both = helpers.hvd_category_labels([GEOSPATIAL, ADDRESSES], "sv")
    assert both == [vocabulary.label(u, "sv") for u in sorted([GEOSPATIAL, ADDRESSES], key=vocabulary.order_key)]
    assert helpers.hvd_category_labels([], "en") == []


def test_data_services_given_as_a_json_string_are_checked_too():
    """A schema that does not split access_services into subfields gives the validator the whole field as a JSON string."""
    from ckanext.hvd.validators import hvd_data_services
    data = {("hvd_category",): [ADDRESSES], ("resources", 0, "url"): "https://example.org/api",
            ("resources", 0, "access_services"): '[{"title": "API", "endpoint_url": ["https://example.org/api"]}]'}
    errors = {}
    hvd_data_services(("hvd_category",), data, errors, {})
    assert any("API description" in message for message in errors[("resources", 0, "access_services")])
    assert ("resources", 0, "url") not in errors   # it is an API


def test_the_precise_option_accepts_a_boolean_or_a_number():
    """_on_off reads a boolean or a number too (in the schema, unicode_safe has already made text of it)."""
    from ckan.plugins import toolkit
    from ckanext.hvd import settings

    for value, expected in ((False, "false"), (0, "false"), (True, "true"), (1, "true"), ("Off", "false")):
        assert settings._on_off(value) == expected, value
    with pytest.raises(toolkit.Invalid):
        settings._on_off("")


def test_the_guidance_page_is_given_only_as_a_web_address(monkeypatch):
    """A value in the configuration file is not checked when saved; the form links to it only when it is an http(s) address."""
    from ckanext.hvd import settings

    for value, expected in (("https://example.org/hvd", "https://example.org/hvd"), ("javascript:alert(1)", ""), ("/hvd", ""), (None, "")):
        monkeypatch.setattr(settings.toolkit, "config", {settings.GUIDANCE: value} if value is not None else {})
        assert settings.guidance_url() == expected, value


def test_a_data_service_endpoint_is_a_web_address_in_a_list_or_alone():
    from ckanext.hvd import validators
    complete = {"title": "API", "endpoint_description": "https://example.org/openapi.json", "documentation": "https://example.org/doc"}
    for endpoint, ok in ((["https://example.org/api"], True), ('["https://example.org/api"]', True), ("https://example.org/api", True),
                         (["https://example.org/tiles/{z}/{x}/{y}"], True),   # ckanext-dcat percent-encodes the braces
                         ([], False), (["", "api"], False), ("", False), (None, False),
                         (["https://example.org/api", "intranet/api"], False),   # every one is exported, the second as text
                         (["Https://example.org/api"], False),   # ckanext-dcat writes it as text: it compares the scheme as written
                         (["https://example.org/api", "", " "], True),   # blank items are left out of the export (profiles.py)
                         ("https://example.org/api,intranet/api", False),   # ckanext-dcat splits a text at its commas
                         ("https://example.org/a,https://example.org/b", True)):
        fields = [field for field, _text in validators.service_problems(dict(complete, endpoint_url=endpoint))]
        assert fields == ([] if ok else ["endpoint_url"]), endpoint
    texts = [text for _field, text in validators.service_problems(dict(complete, endpoint_url=["https://example.org/api", "api"]))]
    assert texts == ["endpoint addresses that are all web addresses"]
    for description in ("Https://example.org/openapi.json", "See the intranet"):
        problems = validators.service_problems(dict(complete, endpoint_url=["https://example.org/api"], endpoint_description=description))
        assert [field for field, _text in problems] == ["endpoint_description"], description
