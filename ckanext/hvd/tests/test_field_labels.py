"""The message on a distribution that is both an API and a bulk download, or neither, names the fields as the dataset type's
schema labels them, in the page's language."""
import pytest
from ckan.tests import factories, helpers

ADDRESSES = "http://data.europa.eu/bna/c_c3de25e4"
CC_BY = "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"
FILE = {"url": "https://example.org/a.csv", "name": "Fil", "download_url": "https://example.org/a.csv", "license": CC_BY}

pytestmark = [
    pytest.mark.integration,
    pytest.mark.ckan_config("ckan.plugins", "hvd scheming_datasets dcat"),
    pytest.mark.ckan_config("scheming.dataset_schemas",
                            "ckanext.hvd.tests.fixtures:hvd_schema.yaml ckanext.hvd.tests.fixtures:hvd_geodata_schema.yaml"),
    pytest.mark.ckan_config("scheming.presets", "ckanext.scheming:presets.json ckanext.hvd:presets.json"),
    pytest.mark.ckan_config("ckanext.dcat.rdf.profiles", "euro_dcat_ap_3 hvd"),
    pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index"),
]


@pytest.mark.ckan_config("ckan.locale_default", "en")
@pytest.mark.ckan_config("ckan.locales_offered", "en sv")
def test_labels_in_several_languages_follow_the_page_and_the_dataset_type(app):
    """A label given per language ({en: ..., sv: ...}) is named in the page's language, from the dataset's own type."""
    sysadmin = factories.SysadminWithToken()
    org = factories.Organization()
    body = {"name": "geo", "title": "Geo", "type": "geodata", "owner_org": org["id"], "hvd_category": [ADDRESSES],
            "resources": [dict(FILE, download_url="")]}
    answer = app.post("/sv/api/3/action/package_create", headers={"Authorization": sysadmin["token"]}, json=body)
    assert answer.status_code == 409, answer.json
    swedish = str(answer.json["error"])
    assert '"API-tjänst"' in swedish and '"Filadress"' in swedish and 'Adressen i "Länk"' in swedish
    english = str(app.post("/api/3/action/package_create", headers={"Authorization": sysadmin["token"]}, json=body).json["error"])
    assert '"API service"' in english and '"File address"' in english and 'The address in "Link"' in english


def test_a_dataset_that_becomes_an_hvd_without_its_type_in_the_call_is_named_with_its_own_labels(app):
    """package_update without "type" (the extension checks before CKAN fills it in): the stored type's labels are used."""
    sysadmin = factories.SysadminWithToken()
    org = factories.Organization()
    helpers.call_action("package_create", context={"user": sysadmin["name"]}, name="geo", title="Geo", type="geodata",
                        owner_org=org["id"], resources=[dict(FILE, download_url="")])
    answer = app.post("/api/3/action/package_update", headers={"Authorization": sysadmin["token"]}, json={
        "id": "geo", "name": "geo", "title": "Geo", "owner_org": org["id"], "hvd_category": [ADDRESSES],
        "type": "dataset"})   # a client that sends another type: CKAN keeps the stored one, and so do the labels
    assert answer.status_code == 409, answer.json
    assert '"File address"' in str(answer.json["error"])


def test_labels_per_language_outside_a_request_give_the_general_words():
    """A background job or a script saves without a request: a {language: text} label cannot be put in a language there
    (scheming_language_text needs one), so the message falls back to the general words instead of failing."""
    from ckan.logic import ValidationError

    sysadmin = factories.Sysadmin()
    org = factories.Organization()
    with pytest.raises(ValidationError) as refused:
        helpers.call_action("package_create", context={"user": sysadmin["name"]}, name="geo", title="Geo", type="geodata",
                            owner_org=org["id"], hvd_category=[ADDRESSES], resources=[dict(FILE, download_url="")])
    text = str(refused.value.error_dict)
    assert "(a data service)" in text and "(a download address)" in text
