"""The check without ckanext-dcat: the extension's other parts work, and the check says what it needs instead of failing."""
import pytest
from ckan.logic import ValidationError
from ckan.tests import factories, helpers

ADDRESSES = "http://data.europa.eu/bna/c_c3de25e4"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.ckan_config("ckan.plugins", "hvd scheming_datasets"),
    pytest.mark.ckan_config("scheming.dataset_schemas", "ckanext.hvd.tests.fixtures:hvd_schema.yaml"),
    pytest.mark.ckan_config("scheming.presets", "ckanext.scheming:presets.json ckanext.hvd:presets.json"),
    pytest.mark.usefixtures("with_plugins", "clean_db", "clean_index"),
]


def _dataset():
    sysadmin = factories.SysadminWithToken()
    org = factories.Organization()
    dataset = helpers.call_action("package_create", context={"user": sysadmin["name"]}, name="adresser", title="Adresser",
                                  owner_org=org["id"], hvd_category=[ADDRESSES],
                                  resources=[{"url": "https://example.org/a.csv", "name": "Fil", "download_url": "https://example.org/a.csv",
                                              "license": "https://creativecommons.org/licenses/by/4.0/"}])
    return sysadmin, dataset


def test_the_action_answers_with_a_validation_error():
    _, dataset = _dataset()
    with pytest.raises(ValidationError, match="ckanext-dcat"):
        helpers.call_action("hvd_validate_dataset", id=dataset["id"])


def test_the_check_page_says_what_it_needs(app):
    sysadmin, dataset = _dataset()
    page = app.get("/dataset/%s/hvd-validate" % dataset["name"], headers={"Authorization": sysadmin["token"]}, status=200)
    assert "ckanext-dcat" in page.get_data(as_text=True)
