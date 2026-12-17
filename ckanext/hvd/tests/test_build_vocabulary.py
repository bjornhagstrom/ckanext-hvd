"""scripts/build_vocabulary.py builds the vocabulary from the SPARQL rows, or stops; no network here."""
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "build_vocabulary.py"
pytestmark = pytest.mark.skipif(not SCRIPT.exists(), reason="the build script is not shipped in the package")


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("build_vocabulary", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def row(uri, order=None, label=None, lang=None, version="2.2"):
    """One row as the SPARQL endpoint returns it (JSON results; a key is left out when the variable is unbound)."""
    out = {"concept": {"value": "http://data.europa.eu/bna/" + uri}}
    if order is not None:
        out["order"] = {"value": order}
    if label is not None:
        out["label"] = {"value": label} if lang is None else {"value": label, "xml:lang": lang}
    if version is not None:
        out["version"] = {"value": version}
    return out


def concept(script, uri, order, name, **changes):
    """Rows for a concept with a label in every EU language (``changes`` replaces or, with None, removes one)."""
    labels = {lang: "%s (%s)" % (name, lang) for lang in script.EU_LANGUAGES}
    labels.update(changes)
    return [row(uri, order, text, lang) for lang, text in labels.items() if text is not None]


def complete(script):
    return concept(script, "c_1", "01", "Geospatial") + concept(script, "c_2", "0101", "Administrative units")


def test_the_rows_become_the_vocabulary(script):
    rows = (concept(script, "c_1", "01", "Geospatial", de=None) + [row("c_1", "01", "Georaum", "DE")]
            + concept(script, "c_2", "0101", "Administrative units"))
    data = script.build(rows, 2)
    assert data["version"] == "2.2" and set(data["languages"]) == script.EU_LANGUAGES
    top, child = data["concepts"]
    assert (top["order"], top["parent"], top["labels"]["de"]) == ("01", None, "Georaum")
    assert (child["order"], child["parent"]) == ("0101", top["uri"])


@pytest.mark.parametrize("extra, message", [
    (lambda s: [row("c_3", None, "Orphan", "en")], "order number none"),
    (lambda s: concept(s, "c_3", "0701", "Orphan"), "no parent with order number 07"),
    (lambda s: concept(s, "c_3", "0101", "Twin"), "share the order number 0101"),
    (lambda s: [row("c_1", "02", "Geospatial (en)", "en")], "order number ['01', '02']"),
    (lambda s: [row("c_1", "01", "Other", "en")], "two labels in en"),
    (lambda s: [row("c_1", "01", "Geospatial (en)", "en", version="2.3")], "one version"),
    (lambda s: [row("c_1", "01", "Geospatial (pt-PT)", "pt-PT")], "language tag pt-pt"),
    (lambda s: concept(s, "c_3", "0102", "Short", sv=None), "c_3: no label in sv"),
])
def test_an_incomplete_vocabulary_is_not_written(script, extra, message):
    with pytest.raises(SystemExit) as stopped:
        script.build(complete(script) + extra(script))
    assert message in str(stopped.value)


def test_a_missing_language_or_a_cut_off_result_stops_it(script):
    without_swedish = [r for r in complete(script) if r["label"].get("xml:lang") != "sv"]
    with pytest.raises(SystemExit, match="languages missing from the result: sv"):
        script.build(without_swedish)
    with pytest.raises(SystemExit, match="2 concepts in the result, 3 in the vocabulary"):
        script.build(complete(script), 3)
    with pytest.raises(SystemExit, match="no concepts"):
        script.build([])


def test_a_result_cut_off_inside_a_language_stops_it(script):
    """Every concept and every EU language is there, but the Norwegian rows were cut off: the row count notices."""
    rows = complete(script)
    with_norwegian = rows + [row(uri, order, "x", lang) for uri, order in (("c_1", "01"), ("c_2", "0101"))
                             for lang in ("nb", "nn")]
    assert script.build(with_norwegian, 2, len(with_norwegian))["languages"][-1] == "sv"
    with pytest.raises(SystemExit, match="%d rows in the result, %d expected" % (len(rows), len(with_norwegian))):
        script.build(rows, 2, len(with_norwegian))


def test_the_row_count_asks_for_the_same_rows(script):
    assert script.SELECT in script.QUERY and script.SELECT in script.ROW_COUNT_QUERY


def test_the_file_is_left_alone_when_the_result_is_incomplete(script, monkeypatch, tmp_path):
    target = tmp_path / "vocabulary.json"
    target.write_text("the old file", encoding="utf-8")
    monkeypatch.setattr(script, "fetch", lambda query=None: [{"n": {"value": "3"}}] if query else complete(script))
    with pytest.raises(SystemExit):
        script.main(target)
    assert target.read_text(encoding="utf-8") == "the old file"
