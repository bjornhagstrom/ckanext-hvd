"""DCAT export of high-value datasets, as a ckanext-dcat RDF profile.

Add it after the DCAT-AP profile: ``ckanext.dcat.rdf.profiles = euro_dcat_ap_3 hvd`` (or your own chain).
ckanext-dcat itself writes ``dcatap:hvdCategory`` from the ``hvd_category`` field. This profile adds what the
HVD rules require next to it: ``dcatap:applicableLegislation`` with the regulation's ELI on the dataset and on every
distribution. Data services (``dcat:accessService`` of a distribution) of an HVD get the same legislation and
categories, the dataset in ``dcat:servesDataset``, the dataset's contact point, the licence of the distribution it serves (unless it has its own licence or rights), a mapping (``skos:exactMatch``) from a licence address that means CC BY 4.0 or CC0 to the EU's address for it, and the documentation page
(``foaf:page``, from the service's ``documentation`` field) and, when the service has its own ``contact_email``, that as its contact point, unless the editor has given
their own: the HVD rules ask for all of these on a service. An empty data service row is left out. Nothing is added to a dataset without an
``hvd_category``.
"""
from ckanext.dcat.profiles import DCATAP, CleanedURIRef, RDFProfile
from ckanext.dcat.utils import resource_uri
from rdflib import BNode, Literal, Namespace, URIRef
from rdflib.namespace import DCAT, DCTERMS, FOAF, RDF, RDFS, SKOS

from ckanext.hvd import vocabulary
from ckanext.hvd.validators import as_list, email_address, empty_service, eu_licence, service_list, web_address

VCARD = Namespace("http://www.w3.org/2006/vcard/ns#")
ELI_ONTOLOGY = Namespace("http://data.europa.eu/eli/ontology#")


def _service_node(item):
    """The node ckanext-dcat makes for a data service row, as a string: its uri, as ckanext-dcat writes it, else the blank node it
    records on the row (access_service_ref); None when neither is there (another profile made the graph)."""
    if item.get("uri"):
        return str(CleanedURIRef(item["uri"]))
    return str(item["access_service_ref"]) if item.get("access_service_ref") else None


class HVDProfile(RDFProfile):
    def graph_from_dataset(self, dataset_dict, dataset_ref):
        values = [uri for uri in as_list(dataset_dict.get("hvd_category")) if vocabulary.get(uri)]
        if not values:
            return
        eli = URIRef(vocabulary.ELI)
        distributions = list(self.g.objects(dataset_ref, DCAT.distribution))
        # An empty data service row (the form stores one when the editor fills in nothing) is no data service, as the checks when
        # saving judge it (validators.empty_service): ckanext-dcat writes it as a node with blank values, if any, which the shapes would
        # judge as an incomplete service. A row is matched with its node as ckanext-dcat makes it (_service_node); a node without a row
        # is judged by the graph: nothing but blank values.
        empty, kept = set(), set()
        for resource in dataset_dict.get("resources", []):
            for item in service_list(resource.get("access_services")):
                node = _service_node(item)
                if node is not None:
                    (empty if empty_service(item) else kept).add(node)
        for distribution in distributions:
            for service in list(self.g.objects(distribution, DCAT.accessService)):
                if str(service) in kept:
                    continue
                if str(service) in empty or (isinstance(service, BNode) and self._blank(service)):
                    self.g.remove((distribution, DCAT.accessService, service))
                    self.g.remove((service, None, None))
        # An uploaded file is a bulk download (validators.distribution_problem): its address, which ckanext-dcat writes as accessURL
        # only, is its download address too.
        for resource in dataset_dict.get("resources", []):
            url = str(resource.get("url") or "").strip()
            if resource.get("url_type") == "upload" and url.startswith(("http://", "https://")):
                distribution = CleanedURIRef(resource_uri(resource))
                if distribution in distributions and (distribution, DCAT.downloadURL, None) not in self.g:
                    self.g.add((distribution, DCAT.downloadURL, CleanedURIRef(url)))
                    self.g.add((CleanedURIRef(url), RDF.type, RDFS.Resource))
        services = {s for d in distributions for s in self.g.objects(d, DCAT.accessService)}
        # A blank endpoint (a JSON list stored without ckanext-scheming, which drops them) is written by ckanext-dcat as an empty text,
        # which the shapes refuse as no address: it is no endpoint, as the checks when saving judge it (validators._requirement_met).
        for service in services:
            for value in list(self.g.objects(service, DCAT.endpointURL)):
                if isinstance(value, Literal) and not str(value).strip():
                    self.g.remove((service, DCAT.endpointURL, value))
        # DCAT-AP requires dcat:accessURL on every distribution. ckanext-dcat writes the resource's url as accessURL only when it differs
        # from download_url, so a bulk download whose url is its download address would have none: the download address is used.
        for distribution in distributions:
            if (distribution, DCAT.accessURL, None) not in self.g:
                for address in [o for o in self.g.objects(distribution, DCAT.downloadURL) if isinstance(o, URIRef)][:1]:
                    self.g.add((distribution, DCAT.accessURL, address))
                    self.g.add((address, RDF.type, RDFS.Resource))
        for distribution in distributions:
            # HVD 3.0.1: a data service states its licence or rights. Unless the editor gave it its own, it is available under the
            # terms of the distribution it serves.
            for service in self.g.objects(distribution, DCAT.accessService):
                if (service, DCTERMS.license, None) not in self.g and (service, DCTERMS.rights, None) not in self.g:
                    for licence in self.g.objects(distribution, DCTERMS.license):
                        self.g.add((service, DCTERMS.license, licence))
        # The shapes accept the EU's own licence addresses, or a licence mapped to one of them: a licence address that means CC BY 4.0
        # or CC0 (validators.eu_licence) is mapped with skos:exactMatch.
        for subject in (*distributions, *services):
            for licence in list(self.g.objects(subject, DCTERMS.license)):
                # ckanext-dcat types a resource's own licence, not the dataset's that a distribution inherits; the shapes ask for the type.
                if not isinstance(licence, Literal) and (licence, RDF.type, DCTERMS.LicenseDocument) not in self.g:
                    self.g.add((licence, RDF.type, DCTERMS.LicenseDocument))
                same = eu_licence(licence) if isinstance(licence, URIRef) else None
                if same and str(licence) != same and (licence, SKOS.exactMatch, None) not in self.g:   # the shapes allow one
                    self.g.add((licence, SKOS.exactMatch, URIRef(same)))
                    self.g.add((URIRef(same), RDF.type, SKOS.Concept))   # a concept of the EU's licence table, as the shapes ask
        for subject in (dataset_ref, *distributions, *services):
            self.g.add((subject, DCATAP.applicableLegislation, eli))
        self.g.add((eli, RDF.type, ELI_ONTOLOGY.LegalResource))
        contacts = list(self.g.objects(dataset_ref, DCAT.contactPoint))
        # HVD 3.0.1 (MUST): the most precise category that applies. The field keeps a chosen dataset's category too (the form needs it),
        # the export carries only the most precise ones.
        leaves = [uri for uri in values if not any(uri in vocabulary.ancestors(other) for other in values if other != uri)]
        for uri in values:
            if uri not in leaves:
                self.g.remove((dataset_ref, DCATAP.hvdCategory, URIRef(uri)))
        for uri in leaves:
            self.g.add((dataset_ref, DCATAP.hvdCategory, URIRef(uri)))
            for service in services:
                self.g.add((service, DCATAP.hvdCategory, URIRef(uri)))
        documentation, own_contact = {}, {}
        for resource in dataset_dict.get("resources", []):
            for item in service_list(resource.get("access_services")):
                node = _service_node(item)
                if node and (item.get("documentation") or "").strip():
                    documentation[node] = item["documentation"].strip()
                if node and (item.get("contact_email") or "").strip():
                    own_contact[node] = item["contact_email"].strip()
        for service in services:
            page = documentation.get(str(service))
            if page and web_address(page) and (service, FOAF.page, None) not in self.g:
                self.g.add((service, FOAF.page, URIRef(page)))
                self.g.add((URIRef(page), RDF.type, FOAF.Document))
            self.g.add((service, DCAT.servesDataset, dataset_ref))   # many-valued: a shared service serves each dataset (catalog export)
            email = own_contact.get(str(service))
            if email and email_address(email) and (service, DCAT.contactPoint, None) not in self.g:
                contact = BNode()   # the service's own contact: an e-mail address
                self.g.add((contact, RDF.type, VCARD.Kind))
                self.g.add((contact, VCARD.hasEmail, URIRef(email if email.lower().startswith("mailto:") else "mailto:" + email)))
                self.g.add((service, DCAT.contactPoint, contact))
            if (service, DCAT.contactPoint, None) not in self.g:
                for contact in contacts:
                    self.g.add((service, DCAT.contactPoint, contact))

    def _blank(self, node):
        """Whether a node has nothing but its type and blank values (text or addresses)."""
        return all(isinstance(value, (Literal, URIRef)) and not str(value).strip()
                   for predicate, value in self.g.predicate_objects(node) if predicate != RDF.type)

    def graph_from_catalog(self, catalog_dict, catalog_ref):
        pass
