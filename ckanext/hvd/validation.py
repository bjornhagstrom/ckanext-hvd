"""Check a dataset's DCAT export against SEMIC's SHACL shapes for DCAT-AP HVD 3.0.1.

The shapes are ``shacl/hvd-SHACL-3.0.1.ttl`` (releases/3.0.1-hvd/html/hvd-SHACL-full.ttl of github.com/SEMICeu/DCAT-AP, branch gh-pages,
fetched 2026-10-31: the "full" file, with the usage-note shapes such as "an HVD has an API" and the category vocabulary shapes; the
shorter shacl/hvd-SHACL.ttl lacks them). Needs pyshacl (``pip install ckanext-hvd[validation]``). Nothing is fetched from the network: the shapes ask for
the category vocabulary in the same graph as the data, so the categories this extension knows are added as skos:Concept.
This is a structural check of the metadata, not a legal assessment of whether a dataset meets Regulation (EU) 2023/138.
"""
import os
import re

import rdflib
from rdflib import BNode, Literal
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS

from ckanext.hvd import settings, vocabulary
from ckanext.hvd.localization import _

SHAPES = os.path.join(os.path.dirname(__file__), "shacl", "hvd-SHACL-3.0.1.ttl")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
VCARD = rdflib.Namespace("http://www.w3.org/2006/vcard/ns#")
HVD_CATEGORY = rdflib.URIRef("http://data.europa.eu/r5r/hvdCategory")

_SEVERITY = {SH.Violation: "violation", SH.Warning: "warning", SH.Info: "info"}


class ValidatorUnavailable(RuntimeError):
    """pyshacl is not installed."""


class ExportUnavailable(RuntimeError):
    """ckanext-dcat (its dcat plugin, with the action dcat_dataset_show) is not enabled."""


def _shapes():
    graph = rdflib.Graph()
    graph.parse(SHAPES, format="turtle")
    return graph


def prepare(graph):
    """What the shapes need that an export does not carry: the categories this extension knows as skos:Concept, and that a vCard
    organization or individual is a vcard:Kind (pyshacl's RDFS inference needs the ontology fact in the graph)."""
    for kind in (VCARD.Organization, VCARD.Individual):   # the export types contact points so; the shapes ask for vcard:Kind
        graph.add((kind, RDFS.subClassOf, VCARD.Kind))
    for uri in set(graph.objects(None, HVD_CATEGORY)):
        if isinstance(uri, rdflib.URIRef) and vocabulary.get(str(uri)):
            graph.add((uri, RDF.type, SKOS.Concept))
            graph.add((uri, SKOS.inScheme, rdflib.URIRef(vocabulary.SCHEME)))
            # The "most precise category" shape asks that no other concept has this one as its broader concept, so what is
            # narrower than a used category must be in the graph (the vocabulary itself is not in the export).
            for concept in vocabulary.concepts():
                if concept["parent"] == str(uri):
                    graph.add((rdflib.URIRef(concept["uri"]), SKOS.broader, uri))
    return graph


def _short(graph, term):
    if isinstance(term, rdflib.URIRef):
        try:
            prefix, _namespace, name = graph.namespace_manager.compute_qname(str(term), generate=False)
            return "%s:%s" % (prefix, name)
        except (ValueError, KeyError):
            return str(term)
    return str(term)


def _local(term):
    return re.split(r"[#/]", str(term))[-1] if term is not None else ""


def friendly(path, component, message):
    """The shapes' own texts are English only (no official translation exists), so the common findings get a text in the page's
    language here, keyed by the property's local name and the kind of rule. Everything else keeps the shapes' English, except a rule
    that combines shapes, whose text lists them in Turtle."""
    name, rule = _local(path), _local(component)
    if "must conform to one or more shapes" in message and ("dct:license" in message or "dct:rights" in message):
        return _("A licence or a rights statement is missing.")
    if "must conform to one or more shapes" in message and ("skos:exactMatch" in message or "owl:sameAs" in message):
        # dct:LicenseDocumentShape/permissive: a licence should be tied to a licence in the EU's vocabulary
        return _("The licence is not tied to one of the EU's licence addresses (CC BY 4.0 or CC0). Use CC BY 4.0 or CC0, given as an "
                 "address the export knows, for example https://creativecommons.org/licenses/by/4.0/.")
    if "HVDCategoryRestriction" in message:
        return _("Use the most precise category: choose the dataset under the category when one fits (HVD 3.0.1 requires it).")
    if "servesDataset" in message and "accessService" in message:
        if message.startswith("Less than 1 values"):
            return _("A high-value dataset must be available through an API (a data service).")
        return _("The licence of a high-value dataset, and of its API, must be CC0 or CC BY 4.0.")
    if "must conform to exactly one shape" in message and "downloadURL" in message:
        return _("A distribution of a high-value dataset is either an API (a data service) or a bulk download (a download address), not both and not neither.")
    if "languageIn" in message and name in ("title", "description"):
        return _("An English version of the text is expected (the HVD reporting asks for it).")
    if rule == "MinCountConstraintComponent":
        texts = {
            "contactPoint": _("A contact point is missing."),
            "distribution": _("The dataset has no distribution: add an API (a data service) or a download address."),
            "page": _("A documentation page is missing."),
            "endpointDescription": _("The link to the API description is missing."),
            "endpointURL": _("The address of the service (endpoint URL) is missing."),
            "applicableLegislation": _("The legislation (Regulation (EU) 2023/138) is not stated."),
            "hvdCategory": _("The HVD category is missing."),
            "title": _("The title is missing."),
            "description": _("The description is missing."),
            "license": _("The licence is missing."),
        }
        return texts.get(name, message)
    if rule == "DatatypeConstraintComponent" and "langString" in message:
        return _("The text has no language tag.")
    if rule == "ClassConstraintComponent" and name == "hvdCategory":
        return _("The category is not a concept in the HVD vocabulary.")
    combined = "must conform to one or more shapes" in message or message.startswith("Value does not conform to Shape")
    if combined and ("vcard:hasEmail" in message or "vcard:hasURL" in message):
        return _("The contact point needs an e-mail address or a web address.")
    if (message.startswith("Node ") and "must conform to" in message) or message.startswith("Value does not conform to Shape ["):
        # A rule that combines several shapes (sh:or, sh:xone, or sh:node around one): pyshacl's text gives the node (<address>,
        # [ blank node ] or Literal) and lists the shapes in Turtle, unreadable on a page
        return _("This part does not meet a rule of DCAT-AP HVD 3.0.1 that combines several properties. See the specification.")
    return message


def _title(graph, focus):
    """The name of the part, so that a finding on one of several data services says which one."""
    if focus is None or isinstance(focus, Literal):
        return ""
    title = graph.value(focus, DCTERMS.title)
    return str(title) if title is not None else ""


_EU_LICENCE_ADDRESSES = {"http://publications.europa.eu/resource/authority/licence/CC_BY_4_0",
                         "http://publications.europa.eu/resource/authority/licence/CC0"}   # validators.EU_LICENCES


def validate_graph(graph):
    """{'conforms', 'violations', 'warnings', 'infos'}; each finding is {severity, path, message, focus, value}."""
    try:
        import pyshacl
    except ImportError as error:
        raise ValidatorUnavailable("pyshacl is not installed") from error
    prepare(graph)
    conforms, results, _text = pyshacl.validate(graph, shacl_graph=_shapes(), advanced=True, inference="rdfs")
    seen, findings = set(), []
    for result in results.subjects(RDF.type, SH.ValidationResult):
        severity = _SEVERITY.get(results.value(result, SH.resultSeverity), "violation")
        path = results.value(result, SH.resultPath)
        message = re.sub(r" on \[.*", "", str(results.value(result, SH.resultMessage) or ""), flags=re.S)   # pyshacl prints the whole node
        raw = message
        if "most granular" in raw or (path is not None and _local(path) == "inScheme"):
            continue   # the detail of the category restriction; the finding on the dataset says it once, in the page's language
        message = friendly(path, results.value(result, SH.sourceConstraintComponent), message)
        if "HVDCategoryRestriction" in raw and not settings.precise_category_required():
            # A sysadmin has switched the requirement off here. The specification still asks for it, and the text says so.
            severity = "warning"
            message = _("The most precise category is required by DCAT-AP HVD 3.0.1, and this dataset names only a category. "
                        "The requirement is switched off on this portal, but a checker of the specification will refuse the dataset. "
                        "Choose the dataset under the category.")
        focus = results.value(result, SH.focusNode)
        value = results.value(result, SH.value)
        if "must conform to one or more shapes" in raw and "skos:exactMatch" in raw and isinstance(focus, rdflib.URIRef):
            if str(focus) in _EU_LICENCE_ADDRESSES:
                continue   # the EU's own address is the licence in its vocabulary; the shape asks a tie only of other licences
            value = rdflib.Literal(str(focus))   # say which licence: the address is otherwise hidden as a node of the export
        kinds = [_short(graph, kind) for kind in graph.objects(focus, RDF.type)] if focus is not None else []
        finding = {
            "severity": severity,
            "path": "" if path is None or isinstance(path, BNode) else _short(results, path),
            "message": message,
            "focus": (", ".join(sorted(kinds)) or ("" if focus is None else str(focus)))
                     + (" – %s" % _title(graph, focus) if _title(graph, focus) else ""),
            "value": "" if value is None or (isinstance(value, rdflib.URIRef) and (value, RDF.type, None) in graph) else str(value),   # no internal addresses
        }
        key = tuple(finding.values())
        if key not in seen:
            seen.add(key)
            findings.append(finding)
    order = {"violation": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda finding: (order[finding["severity"]], finding["focus"], finding["path"]))
    return {
        "conforms": not any(f["severity"] == "violation" for f in findings),
        "violations": [f for f in findings if f["severity"] == "violation"],
        "warnings": [f for f in findings if f["severity"] == "warning"],
        "infos": [f for f in findings if f["severity"] == "info"],
    }


def validate_dataset(dataset_id, context):
    """The dataset's export (what dcat_dataset_show gives, with the user's permissions) checked against the shapes."""
    import ckan.plugins.toolkit as toolkit

    try:
        export = toolkit.get_action("dcat_dataset_show")
    except KeyError:   # ckanext-dcat is not installed or its dcat plugin is not enabled
        raise ExportUnavailable()
    turtle = export(context, {"id": dataset_id, "format": "turtle"})
    graph = rdflib.Graph()
    graph.parse(data=turtle, format="turtle")
    return validate_graph(graph)
