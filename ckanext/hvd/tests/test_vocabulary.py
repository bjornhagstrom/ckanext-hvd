import json
from pathlib import Path

import pytest

from ckanext.hvd import helpers, vocabulary

GEOSPATIAL = "http://data.europa.eu/bna/c_ac64a52d"
MOBILITY = "http://data.europa.eu/bna/c_b79e35eb"
ADMIN_UNITS = "http://data.europa.eu/bna/c_9427236f"
WATERWAYS = "http://data.europa.eu/bna/c_b151a0ba"
EU_LANGUAGES = {"bg", "cs", "da", "de", "el", "en", "es", "et", "fi", "fr", "ga", "hr",
                "hu", "it", "lt", "lv", "mt", "nl", "pl", "pt", "ro", "sk", "sl", "sv"}

ALL_LANGUAGES = EU_LANGUAGES | {"nb", "nn"}


def _sub_dataset():
    return next(c["uri"] for c in vocabulary.concepts() if len(c["order"]) == 6)


def test_the_vocabulary_is_the_eu_one():
    concepts = vocabulary.concepts()
    assert len(concepts) == 96
    assert sum(1 for c in concepts if c["parent"] is None) == 6


def test_the_file_has_every_eu_language_for_every_concept():
    data = json.loads((Path(vocabulary.__file__).parent / "vocabulary.json").read_text(encoding="utf-8"))
    assert set(data["languages"]) == ALL_LANGUAGES
    assert all(ALL_LANGUAGES <= {code for code, text in c["labels"].items() if text.strip()} for c in data["concepts"])
    assert not any("&amp;" in text or "&#" in text for c in data["concepts"] for text in c["labels"].values())
    geospatial = next(c for c in data["concepts"] if c["uri"] == GEOSPATIAL)["labels"]
    assert (geospatial["sv"], geospatial["en"], geospatial["de"]) == ("Geospatiala data", "Geospatial", "Georaum")


def test_the_levels_follow_the_order_numbers():
    admin = vocabulary.get(ADMIN_UNITS)
    assert (admin["order"], admin["parent"]) == ("0101", GEOSPATIAL)
    sub = vocabulary.get(_sub_dataset())
    assert vocabulary.ancestors(sub["uri"]) == [WATERWAYS, MOBILITY]
    assert vocabulary.ancestors(GEOSPATIAL) == []


@pytest.mark.ckan_config("ckanext.hvd.hidden_orders", "")
def test_everything_is_offered_when_nothing_is_hidden():
    assert len(vocabulary.categories()) == 6
    assert len(vocabulary.datasets_of(MOBILITY)) == 1 + 1 + 25  # transport networks, inland waterways, its 25


@pytest.mark.ckan_config("ckanext.hvd.hidden_orders", "0602")
def test_inland_waterways_can_be_hidden():
    uris = {c["uri"] for c in vocabulary.datasets_of(MOBILITY)}
    assert WATERWAYS not in uris and _sub_dataset() not in uris and len(uris) == 1


@pytest.mark.ckan_config("ckan.locale_default", "en")
def test_labels_follow_the_language_then_english_then_the_address():
    assert vocabulary.label(ADMIN_UNITS, "sv") == "Administrativa enheter"
    assert vocabulary.label(ADMIN_UNITS, "en") == "Administrative units"
    assert vocabulary.label(ADMIN_UNITS, "de") == "Verwaltungseinheiten"
    assert vocabulary.label(ADMIN_UNITS, "nn") == "Administrative einingar"
    assert vocabulary.label(ADMIN_UNITS, "xx") == "Administrative units"
    assert vocabulary.label(ADMIN_UNITS, None) == "Administrative units"
    assert vocabulary.label("http://example.org/x", "sv") == "http://example.org/x"


@pytest.mark.ckan_config("ckan.locale_default", "fi")
def test_an_unknown_language_falls_back_to_the_portals_default_first():
    assert vocabulary.label(ADMIN_UNITS, "ja") == "Hallinnolliset yksiköt"
    assert vocabulary.label(ADMIN_UNITS, "fr") == "Unités administratives"


def test_a_locale_with_a_region_uses_its_language():
    assert vocabulary.language_code("pt_BR") == "pt"
    assert vocabulary.language_code(" sv-SE ") == "sv"
    assert vocabulary.label(ADMIN_UNITS, "sv_SE") == "Administrativa enheter"
    assert vocabulary.label(ADMIN_UNITS, "pt_BR") == "Unidades administrativas"
    assert vocabulary.label(ADMIN_UNITS, "nn_NO") == "Administrative einingar"


def test_ckans_norwegian_locale_uses_bokmal():
    assert vocabulary.language_code("no") == vocabulary.language_code("nb_NO") == "nb"
    assert vocabulary.label(ADMIN_UNITS, "no") == vocabulary.label(ADMIN_UNITS, "nb_NO") == "Administrative enheter"


@pytest.mark.ckan_config("ckan.locales_offered", "sv en")
def test_a_language_the_portal_does_not_offer_can_still_be_asked_for():
    """A reader without a page (MCP) may ask for any language."""
    assert helpers.hvd_category_labels([ADMIN_UNITS], "fr") == ["Unités administratives"]


def test_the_form_label_helper_follows_the_language():
    labels = vocabulary.get(ADMIN_UNITS)["labels"]
    assert helpers.hvd_label(labels, "de_AT") == "Verwaltungseinheiten"
    assert helpers.hvd_label(labels, "no") == "Administrative enheter"


@pytest.mark.ckan_config("ckan.locale_default", "ja")
def test_english_comes_after_a_default_the_vocabulary_does_not_have():
    assert vocabulary.label(ADMIN_UNITS, "xx") == "Administrative units"


@pytest.mark.ckan_config("ckan.locale_default", "no")
def test_the_default_locale_is_read_like_the_page_language():
    assert vocabulary.label(ADMIN_UNITS, "ja") == "Administrative enheter"


@pytest.mark.ckan_config("ckan.locale_default", "fi")
def test_without_a_page_the_names_follow_the_default_locale():
    """MCP, the command line and background jobs have no page language."""
    assert vocabulary.page_language() is None
    assert helpers.hvd_category_labels([ADMIN_UNITS]) == ["Hallinnolliset yksiköt"]
    assert vocabulary.label(ADMIN_UNITS) == "Hallinnolliset yksiköt"


def test_a_blank_label_is_passed_over():
    assert vocabulary.pick_label({"de": " ", "fr": "Unités administratives"}, "de") == "Unités administratives"
