#!/usr/bin/env python3
"""Rebuilds ckanext/hvd/vocabulary.json from the EU vocabulary "High-value dataset categories"
(http://data.europa.eu/bna/asd487ae75), with one query to the SPARQL endpoint of the EU Publications Office.

    python3 scripts/build_vocabulary.py            # writes ckanext/hvd/vocabulary.json

Each concept: its URI, EU's order number (the hierarchy: 01 category, 0101 dataset, 060201 sub-dataset),
its parent, and its labels in every language the EU vocabulary has (the 24 official languages of the EU,
and Norwegian). The parent is taken from the order number, because skos:broader in the EU data is not
consistent for the inland waterways branch. Run it when the EU publishes a new version of the vocabulary,
review the diff, and update the tests that count concepts.
"""
import datetime
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

SCHEME = "http://data.europa.eu/bna/asd487ae75"
ENDPOINT = "https://publications.europa.eu/webapi/rdf/sparql"
HEADERS = {"Accept": "application/sparql-results+json", "User-Agent": "ckanext-hvd (+https://github.com/bjornhagstrom)"}
PREFIXES = """
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX euvoc: <http://publications.europa.eu/ontology/euvoc#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
"""
SELECT = """SELECT DISTINCT ?concept ?order ?label ?version WHERE {
  ?concept skos:inScheme <%s> .
  FILTER NOT EXISTS { ?concept owl:deprecated true }
  OPTIONAL { ?concept euvoc:order ?order }
  OPTIONAL { ?concept skos:prefLabel ?label }
  OPTIONAL { <%s> owl:versionInfo ?version }
}""" % (SCHEME, SCHEME)
QUERY = PREFIXES + SELECT
# The number of rows in the same result, asked separately, so that a result cut off by the endpoint's row limit is
# noticed even when every concept is still in it (all the labels in one language could be the part cut off).
ROW_COUNT_QUERY = PREFIXES + "SELECT (COUNT(*) AS ?n) WHERE { %s }" % SELECT
# The number of concepts, asked separately, so that a result cut off by the endpoint's row limit is noticed.
COUNT_QUERY = """
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT (COUNT(DISTINCT ?concept) AS ?n) WHERE {
  ?concept skos:inScheme <%s> .
  FILTER NOT EXISTS { ?concept owl:deprecated true }
}
""" % SCHEME
# The 24 official languages of the EU: each must be in the result.
EU_LANGUAGES = {"bg", "cs", "da", "de", "el", "en", "es", "et", "fi", "fr", "ga", "hr",
                "hu", "it", "lt", "lv", "mt", "nl", "pl", "pt", "ro", "sk", "sl", "sv"}


def fetch(query=QUERY):
    body = urllib.parse.urlencode({"query": query}).encode()
    request = urllib.request.Request(ENDPOINT, data=body, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))["results"]["bindings"]


def build(rows, expected_concepts=None, expected_rows=None):
    """The vocabulary from the query's rows; stops (SystemExit) rather than write an incomplete file."""
    concepts, versions, problems = {}, set(), []
    if expected_rows is not None and len(rows) != expected_rows:
        problems.append("%d rows in the result, %d expected (cut off?)" % (len(rows), expected_rows))
    for row in rows:
        uri = row["concept"]["value"]
        concept = concepts.setdefault(uri, {"uri": uri, "orders": set(), "labels": {}})
        if "order" in row:
            concept["orders"].add(row["order"]["value"])
        language = row.get("label", {}).get("xml:lang", "").lower()
        if language:
            text = row["label"]["value"].strip()
            if not re.fullmatch(r"[a-z]{2,3}", language):
                problems.append("%s: language tag %s (expected a plain language code)" % (uri, language))
            elif concept["labels"].get(language, text) != text:
                problems.append("%s: two labels in %s" % (uri, language))
            else:
                concept["labels"][language] = text
        if "version" in row:
            versions.add(row["version"]["value"])
    if not concepts:
        problems.append("no concepts")
    if expected_concepts is not None and len(concepts) != expected_concepts:
        problems.append("%d concepts in the result, %d in the vocabulary (cut off?)" % (len(concepts), expected_concepts))
    if len(versions) != 1:
        problems.append("expected one version of the vocabulary, got %s" % (sorted(versions) or "none"))
    for concept in concepts.values():
        orders = sorted(concept.pop("orders"))
        concept["order"] = orders[0] if len(orders) == 1 else ""
        if not re.fullmatch(r"(?:[0-9]{2})+", concept["order"]):
            problems.append("%s: order number %s" % (concept["uri"], orders or "none"))
    languages = sorted({language for c in concepts.values() for language in c["labels"]})
    for concept in concepts.values():
        missing = [language for language in languages if not concept["labels"].get(language)]
        if missing:
            problems.append("%s: no label in %s" % (concept["uri"], ", ".join(missing)))
    if not EU_LANGUAGES <= set(languages):
        problems.append("languages missing from the result: %s" % ", ".join(sorted(EU_LANGUAGES - set(languages))))
    concepts = sorted(concepts.values(), key=lambda c: c["order"])
    by_order = {}
    for concept in concepts:
        if concept["order"] in by_order:
            problems.append("%s and %s share the order number %s" % (by_order[concept["order"]], concept["uri"], concept["order"]))
        elif concept["order"]:
            by_order[concept["order"]] = concept["uri"]
    for concept in concepts:
        concept["labels"] = dict(sorted(concept["labels"].items()))
        concept["parent"] = by_order.get(concept["order"][:-2]) if len(concept["order"]) > 2 else None
        if len(concept["order"]) > 2 and concept["parent"] is None:
            problems.append("%s: no parent with order number %s" % (concept["uri"], concept["order"][:-2]))
    if problems:
        sys.exit("the vocabulary is incomplete, nothing written:\n" + "\n".join(problems))
    return {"scheme": SCHEME, "version": versions.pop(), "fetched": datetime.date.today().isoformat(),
            "languages": languages, "concepts": concepts}


def main(target):
    expected_concepts = int(fetch(COUNT_QUERY)[0]["n"]["value"])
    expected_rows = int(fetch(ROW_COUNT_QUERY)[0]["n"]["value"])
    data = build(fetch(), expected_concepts, expected_rows)
    Path(target).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote %d concepts in %d languages (vocabulary version %s) to %s"
          % (len(data["concepts"]), len(data["languages"]), data["version"], target))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "ckanext" / "hvd" / "vocabulary.json")
