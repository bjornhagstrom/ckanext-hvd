# Changelog

## [0.3.0] - 2026-12-28

The first release on PyPI. Saving is stricter for a high-value dataset than in 0.2.0: see the licence, the API-or-download rule and the data
service's endpoint under Changed. A dataset saved before keeps its values; the checks apply the next time it is saved.

### Added

- A distribution with a download address and no access address gets its download address as `dcat:accessURL`, which DCAT-AP requires
  (ckanext-dcat leaves it out when the resource's url and download_url are the same). An uploaded file counts as a bulk download, and its
  address is exported as `dcat:downloadURL`.
- The category and dataset names are in every language of the EU vocabulary: the 24 official languages of the EU and Norwegian (`nb`, `nn`),
  not only Swedish and English. A locale with a region (`pt_BR`, `sv_SE`) uses its language's names, and CKAN's `no` uses Bokmål; before, they
  fell back to English. A language without names falls back to `ckan.locale_default` before English, as ckanext-scheming does; so do
  readers without a page (`hvd_category_labels` for MCP, messages from the command line), which before got English.
- CKAN 2.10 is supported: the suite passes on it without changes to the extension, and the CI matrix runs the newest 2.10 next to 2.11.1, the newest 2.11 and 2.12.

### Changed

- When saving, the message for a distribution that is both an API and a bulk download, or neither, names the fields as the
  dataset type's ckanext-scheming schema labels them (`access_service_ids`, `access_services`, `download_url`), in the page's
  language, and says what to do: fill in one of them, not both, or, when neither is filled in, that one is needed and that the
  address in the resource's `url` does not count. An uploaded file is named as such. Without scheming or a label it
  says "a data service" and "a download address". The export check (`/dataset/<id>/hvd-validate`) keeps its general text.
- The licence check follows what the export carries, as the HVD 3.0.1 shapes judge it. A licence counts only when the export can say it is
  CC0 or CC BY 4.0: CKAN's own `cc-by` (opendefinition.org's page for every version of CC BY) is now refused, and a licence that is not an
  address is refused on a distribution. A distribution without its own licence needs one unless ckanext-dcat passes on the dataset's
  (`ckanext.dcat.resource.inherit.license`); a new licence on such an HVD is checked against the distributions that inherit it. The export
  maps Creative Commons' and SPDX's addresses for CC BY 4.0 and CC0, and CKAN's `cc-zero`, to the EU's licence addresses with
  `skos:exactMatch` (unless the licence already has one), which the shapes accept, and gives an inherited licence the type
  `dct:LicenseDocument`.
- The message for a dataset's licence says why it is refused (CKAN's `cc-by` has no version, the licence has no address, or it is neither
  CC0 nor CC BY 4.0) and names the licences in the portal's list that can be used, or, when there are none, what to do.
- Each distribution of an HVD must be an API (a data service) or a bulk download (`download_url`), not both and not neither, as the shapes
  require; before, only the check page found it.
- A download address must be a web address, and a data service's own licence CC0 or CC BY 4.0 given as an address.
- A data service of an HVD needs an endpoint address (`endpoint_url`); every endpoint address and the API description (`endpoint_description`)
  must be a web address as ckanext-dcat writes one (starting with `http://` or `https://`; a text is read as ckanext-dcat reads it, split
  at its commas), as the shapes require both as addresses; before, an empty endpoint or a description in words was saved and only the
  check page found it. A blank endpoint is left out of an HVD's export.
- The release workflow publishes only after the tests and the check of CKAN imports pass; every action in the workflows is pinned to a
  commit.
- `scripts/build_vocabulary.py` reads the vocabulary with one query to the SPARQL endpoint of the EU Publications Office instead of one request per concept, leaves out deprecated concepts, and writes nothing when the result is incomplete
  (no concepts, fewer concepts or rows than the endpoint counts, a missing EU language, order number, parent or label, two versions, two labels in one language).
- Tested with ckanext-dcat 2.4.6 (before: 2.4.4); the test image installs it.

### Fixed

- The check of the most precise category when saving also covers inland waterways (0602), a dataset with datasets under it: before,
  only the six top categories were checked, so 0602 alone was accepted although the HVD 3.0.1 shapes refuse it. The check now follows
  the EU vocabulary, not what the form offers: a category whose datasets `ckanext.hvd.hidden_orders` hides is no longer accepted alone.
- `package_update` checks that the user may edit the dataset before the extension reads its resources for the HVD checks; before, a user
  without that right could get the validation messages (licences, data services) instead of "not authorised".
- The check page answers with a validation error when ckanext-dcat is not enabled, instead of a server error.
- The dataset page loads the style of the HVD badge (it was loaded only with the form).
- An empty data service row, which the form stores when the editor fills in nothing, is no longer exported as an empty `dcat:DataService`
  with the HVD marks. A data service with an address of its own (`uri`) gets its documentation page and contact in the export too.
- The chained `package_update` checks all the resources only when a dataset becomes an HVD; before, it checked them at every update of an
  HVD, so an HVD saved before a stricter check could not be corrected one resource at a time. That works on CKAN 2.12, which validates
  only the resources that change; 2.10 and 2.11 validate them all at each save.
- One English name showed `&amp;` instead of `&` ("…regulation zones & reporting units"); fixed.
- The package declares the ckanext namespace, so it installs and loads on CKAN 2.11.1.
- The check page answers 404 for a dataset the user may not read, as CKAN's dataset page does, so it no longer tells that a private
  dataset exists. With `ckan.auth.reveal_private_datasets` on, as in CKAN, a signed-in user gets 403 and a visitor is sent to the login.
  A user who can read the dataset but not edit it still gets 403.
- The message at a field in the form uses CKAN's own `error-block` style; before, it was red text on a red background.
- The check page no longer shows pyshacl's raw text for a rule that combines shapes: a licence not tied to one of the EU's licence addresses
  (named in the finding) and a contact point without an e-mail or web address (of the dataset or of a data service) get their own message,
  and other such rules a general one.
  The EU's own licence addresses no longer get that warning.
- A data service of an HVD serves the dataset (`dcat:servesDataset`) also when the editor gave it other datasets, and in the catalogue
  export a service shared by several HVDs serves each of them; before, only the first, or only the editor's.
- `ckanext.hvd.guidance_url` is linked from the form only when it is an http(s) address, also when set in the configuration file; a
  site-relative path such as `/pages/hvd`, which 0.2.0 linked, is no longer linked: give the full address.
- The check page links back to the dataset with its own type's page (for example `/geodata/<name>`), not always `/dataset/<name>`.

## [0.2.0] - 2026-11-01

Beta. `ckanext.hvd.hidden_orders` is empty by default (it was `0602`, which hid the inland waterways datasets: a choice for a catalogue
without waterways, now one line of configuration). README rewritten, CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, TESTING and a CI workflow added;
The suite has been run on CKAN 2.12 (Python 3.14) and 2.11.7 (Python 3.10); the CI matrix adds 2.11.1.

- New template helper `hvd_category_labels(value, language)` and the key `mcp_display_helper` on the `hvd_category` preset, so a reader without a page (an MCP server such as ckanext-fynd) gets the category names instead of the URIs.
- Data services from ckanext-data-service-registry (`access_service_ids`, optional) are checked for an HVD like embedded ones (name, API description,
  documentation page), naming the service, also when only the category changes; without the registry nothing changes.

- The check page (`hvd-validate`) names the part a finding concerns (for a data service, its title), writes a dataset without any distribution
  in the page's language, and shows no internal addresses and no detail results of the category rule (with the requirement off only the
  one warning remains).
- **The most precise category is required when saving** (HVD 3.0.1): a category with datasets under it needs one of them. A sysadmin can
  switch it off on CKAN's configuration page (option `ckanext.hvd.require_precise_category`, default on); the check page then shows the
  finding as a warning that says the specification still requires it.
- **The licence is checked when saving** (`hvd_licence`, in the `hvd_category` preset): CC0 or CC BY 4.0 for the dataset and each
  distribution's own licence, so it does not depend on another extension for it.
- A notice in the form: mark only datasets that strictly meet the conditions, with links to the regulation and, with
  `ckanext.hvd.guidance_url`, to the catalogue's own page. The options are on CKAN's configuration page (`update_config_schema`).

- The check uses SEMIC's *full* SHACL file (`html/hvd-SHACL-full.ttl`, 3.0.1), not the shorter `shacl/hvd-SHACL.ttl`: it adds the rules
  that an HVD has an API, that a distribution is an API or a bulk download, that the licence is CC0 or CC BY 4.0, that a data service states
  its licence or rights, that the most precise category is used, and that an English title and description are expected (warning).
- **The export carries the most precise category only** (HVD 3.0.1, MUST). The field still stores the category above a chosen dataset (the
  form needs it); the profile leaves it out of the RDF.
- A data service without its own licence or rights gets the licence of the distribution it serves (the shapes ask for one).
- Texts in the page's language for the new findings.

- A data service's own `contact_email` (optional subfield of `access_services`) is written as its contact point; it must be an e-mail
  address. `documentation` and `contact_email` must be values that can be written as an IRI.
- The common findings of the HVD check have texts in the page's language (Swedish catalogue); the rest keep the shapes' English.

- DCAT-AP HVD 3.0.1: a check of a dataset's DCAT export against SEMIC's SHACL shapes (`ckanext/hvd/shacl/`): the action
  `hvd_validate_dataset`, the page `/dataset/<id>/hvd-validate` and a link on the dataset page for editors. Needs pyshacl
  (`pip install ckanext-hvd[validation]`); nothing is fetched from the network.
- Server-side validation: a data service of a high-value dataset needs a name, an API description (`endpoint_description`) and a
  documentation page (`documentation`), as the 3.0.1 shapes ask. The export writes the documentation page as `foaf:page`.

- The form posts back stored categories it does not offer (see `ckanext.hvd.hidden_orders`), so saving a dataset
  in the form no longer drops a value that was set through the API.
- Data services of an HVD distribution get `applicableLegislation`, `hvdCategory`, `servesDataset` and the dataset's contact point.

## [0.1.0] - 2026-10-06

First version: the Scheming preset `hvd_category` (checkbox, categories, datasets), the display snippet, the validator
(known values only, ancestors added), the `hvd` RDF profile (`applicableLegislation` on dataset and distributions),
the EU vocabulary (96 concepts, version 2.2) with its build script, and Swedish translations.
