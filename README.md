# ckanext-hvd

High-value datasets (HVD) in CKAN, for catalogues that publish DCAT-AP: a form field where an editor ticks "this is a high-value
dataset" and picks the category (and the dataset under it) from the EU vocabulary, a display on the dataset page, the DCAT markers the HVD
rules ask for in the export, checks when the dataset is saved, and a check of the export against SEMIC's SHACL shapes for
[DCAT-AP HVD 3.0.1](https://semiceu.github.io/DCAT-AP/releases/3.0.1-hvd/) (published 30 October 2026).

**Status: beta (version 0.3.0).** On PyPI since 0.3.0, see [Installation](#installation). It
has not had a formal security audit (see [SECURITY.md](SECURITY.md)). MIT licence; the bundled SHACL shapes and vocabulary are third-party
material, see [NOTICE](NOTICE).

## Compatibility

- CKAN 2.10, CKAN 2.11.1 or later 2.11 releases, and CKAN 2.12. The continuous-integration matrix runs the newest 2.10, 2.11.1 (the oldest
  supported 2.11), the newest 2.11 and 2.12. CKAN 2.11.0 and 2.9 and older are not supported.
- Python 3.10 (with CKAN 2.10 and 2.11) and 3.14 (with CKAN 2.12) are tested.
- Python 3.10 or later (`python_requires`).
- [ckanext-scheming](https://github.com/ckan/ckanext-scheming) for the form field (3.1.0 is tested). It is not installed by this package.
- `rdflib` 6.1.1 or later (installed with the extension).
- [ckanext-dcat](https://github.com/ckan/ckanext-dcat) 2.4 or later (2.4.6 is tested) for the export and for the check page; it is the optional extra
  `dcat`. `pyshacl` 0.30 or later (0.30 is tested) for the SHACL check is the optional extra `validation`.
- Optional: ckanext-data-service-registry, a separate extension (not yet published), see "Data services from a registry" below. Without it nothing changes.

## Why

Commission Implementing Regulation (EU) 2023/138 lists the datasets that public bodies must publish as open data, in six categories
(geospatial, earth observation and environment, meteorological, statistics, companies and company ownership, mobility). A dataset that is
one is marked in DCAT-AP with `dcatap:applicableLegislation` (the regulation's ELI) and `dcatap:hvdCategory`. ckanext-dcat already reads and
writes both fields; it has no values to choose from and no form for it. This extension adds those, and the HVD 3.0.1 rules around them.

Tagging a dataset as HVD is not enough for the EU's reporting: a dataset counts only when the regulation is also given on a distribution
or data service, and its category is the most precise one
([data.europa.eu's reporting queries](https://dataeuropa.gitlab.io/data-provider-manual/hvd/sparql_queries/)). This is where Swedish HVDs
failed: in December 2026 all 360 of them failed the Commission's validation, almost all for these two errors
([Sveriges dataportal](https://docs.dataportal.se/hvd/)). This extension writes the regulation on the dataset, on every distribution and
on every data service, and by default refuses to save a category that has datasets under it unless one of them is chosen.

## What it does

### Form, value, page, export

- **The form field** (Scheming preset `hvd_category`): a checkbox (the field's label, by default "High-value dataset (HVD)"), then the categories, then the datasets under
  the chosen categories (a list that follows the choice). Nothing ticked means the dataset is not an HVD and nothing is stored. A notice says
  to mark only datasets that strictly meet the conditions, with a link to the regulation and, when `ckanext.hvd.guidance_url` is set, to your
  own page about which datasets may be marked.
- **The value**: a list of concept URIs from the EU vocabulary (`http://data.europa.eu/bna/asd487ae75`, 96 concepts: 6 categories, 90 datasets,
  labels in the 24 official languages of the EU and in Norwegian, `nb` and `nn`). Choosing a dataset also stores its category (and its dataset, for the inland waterways branch).
- **The page**: an "HVD" badge with the category and datasets, labelled in the page's language.
- **Languages of the names** (the form, the page, the messages and `hvd_category_labels`): the page's language, else `ckan.locale_default`
  (as ckanext-scheming's `scheming_language_text`), else English. A locale with a region uses its language (`pt_BR` uses `pt`), and CKAN's
  Norwegian locale `no` uses Bokmål (`nb`). The names are the EU's own translations, bundled in the package (about 0.4 MB in memory), so
  nothing is fetched and no translator has to translate them again.
- **The export** (an RDF profile, `hvd`): `dcatap:applicableLegislation` with the regulation's ELI on the dataset and on every distribution, and
  `dcatap:hvdCategory`. HVD 3.0.1 requires the most precise category, so the export carries that one only (the page shows the category with its
  dataset under it). Nothing is added to a dataset that is not an HVD.
- **Data services**: a distribution's data service (ckanext-dcat's `access_services`) gets the same legislation and categories,
  `dcat:servesDataset`, and the dataset's contact point unless it has its own (`contact_email` on the service). A service without its own
  licence or rights gets the licence of its distribution in the export. `documentation` is written as `foaf:page`. An empty data service row
  (the form stores one when the editor fills in nothing) is no data service and is left out of the export.
- **Distribution addresses**: DCAT-AP requires `dcat:accessURL`. ckanext-dcat writes a resource's `url` as `dcat:accessURL` only when it
  differs from `download_url`, so a distribution with `dcat:downloadURL` and no `dcat:accessURL` gets its download address as its access
  address. An uploaded file's address is written as `dcat:downloadURL` too, since it is a bulk download.
- **Licences in the export**: the HVD 3.0.1 shapes accept the EU's addresses for CC BY 4.0 and CC0
  (`http://publications.europa.eu/resource/authority/licence/CC_BY_4_0` and `.../CC0`), or a licence mapped to one of them. A licence address
  that means exactly one of the two (Creative Commons' own addresses for CC BY 4.0 and CC0 1.0, SPDX's, and opendefinition.org's page for CC0,
  which is CKAN's `cc-zero`) gets `skos:exactMatch` to the EU's address on the distributions and data services of an HVD, unless it already
  has one (the shapes allow one). The licence node is shared, so in a catalogue export the mapping is there for every dataset with that
  licence. A licence a distribution inherits from the dataset gets the type `dct:LicenseDocument`, which ckanext-dcat gives only a resource's
  own licence and the shapes ask for.

### Checks when a dataset is saved

- **Most precise category** (3.0.1, MUST): a category that has datasets under it needs one of them. A sysadmin can switch this off on CKAN's
  configuration page (`/ckan-admin/config`, "High-value datasets (HVD)"); the file option `ckanext.hvd.require_precise_category` sets the
  default (on). Off, the dataset is saved, and the check page and the form say that the specification still requires it.
- **Licence**: the dataset's licence, and the licence each distribution is exported with, must be CC0 or CC BY 4.0 given as an address the
  export can say is one of them (see "Licences in the export"; validator `hvd_licence`, part of the preset). The dataset's licence id is
  judged by the address CKAN's licence list gives it: CKAN's own `cc-by` points at opendefinition.org's page for every version of CC BY, so it
  is refused; offer CC BY 4.0 in your licence list with its address (`https://creativecommons.org/licenses/by/4.0/`). CKAN's `notspecified`
  counts as no licence. A resource's own `license`, and a data service's, is written as it is, so it must be such an address. A distribution is
  exported with its own licence, else, only when ckanext-dcat's `ckanext.dcat.resource.inherit.license = true`, with the dataset's; without
  that option every distribution of an HVD needs its own. A schema with other field names adds its own check.
- **API or bulk download** (3.0.1, the shapes): each distribution of an HVD has a data service or a download address (`download_url`, a web
  address, written as `dcat:downloadURL`; or an uploaded file), not both and not neither. A link in a resource's `url` is not a download
  address in the export, so add `download_url` to the resource fields of the schema (ckanext-dcat's DCAT-AP schemas have it).
- **Data services**: a data service of an HVD needs `title`, `endpoint_url` (at least one, and every one a web address),
  `endpoint_description` (the API description, mandatory in 3.0.1, a web address) and `documentation` (a web address); `contact_email` must
  be an e-mail address. Add `documentation` and `contact_email` to the `access_services` subfields of the schema, and `uri` if a service is
  to be exported with an address of its own.
- **Which resources are checked**: on CKAN 2.12, CKAN validates only the resources that change, and so do these checks; CKAN 2.10 and 2.11
  validate every resource at each save. A dataset that becomes an HVD is checked with all its resources on every version (the extension
  chains `package_update`), with the messages on the HVD field. On CKAN 2.12 an HVD saved before a check became stricter can be corrected
  one resource at a time; on 2.10 and 2.11 it is corrected in one save, or by taking the HVD mark off, correcting the dataset and putting the
  mark back.
- **Data services from a registry**: a resource can point at services in ckanext-data-service-registry (a separate extension, not yet published; `access_service_ids`, optional). They are
  checked the same way when the dataset is saved, with the service named in the message, and the export treats them like embedded ones when the
  registry's profile comes before `hvd` in the profile chain. Without the registry nothing changes.

### Check against DCAT-AP HVD 3.0.1

The action `hvd_validate_dataset` (anyone who may edit the dataset), the page `/dataset/<id>/hvd-validate` and a link on the dataset page check
the dataset's DCAT export against SEMIC's SHACL shapes with pyshacl (`pip install "ckanext-hvd[validation]"`). The shapes are
`releases/3.0.1-hvd/html/hvd-SHACL-full.ttl` of github.com/SEMICeu/DCAT-AP (branch gh-pages, licence CC BY 4.0, fetched 2026-10-31), bundled in
`ckanext/hvd/shacl/`. It is a structural check of the metadata, not a legal assessment. The common findings have a text in the page's language
(Swedish; no official translation of the shapes exists), the rest keep the shapes' English. Nothing is fetched from the network and nothing is saved.

## Installation

Install the extension into the virtualenv that CKAN runs in, together with ckanext-scheming (and, for the export and the
check page, ckanext-dcat):

```
pip install "ckanext-hvd[validation,dcat]==0.3.0" ckanext-scheming==3.1.0
```

From a source checkout (add `-e` for an editable install):

```
pip install ".[validation,dcat]"
```

Or build a wheel and install that (`python -m build` needs the `build` package; the wheel is written to `dist/`):

```
python -m build
pip install "dist/ckanext_hvd-0.3.0-py3-none-any.whl[validation,dcat]"
```

The templates, assets, compiled translations (`.mo`), vocabulary, presets, option declarations and SHACL shapes are packaged; nothing needs to be
compiled or copied.

There are no database migrations and no command-line commands: the value is stored in the dataset, like any other Scheming field.

## Configuration

Add the plugin, the preset and the profile to `ckan.ini`:

```ini
ckan.plugins = ... scheming_datasets dcat hvd
scheming.dataset_schemas = <your schema>
scheming.presets = ckanext.scheming:presets.json ckanext.dcat.schemas:presets.yaml ckanext.hvd:presets.json
ckanext.dcat.rdf.profiles = euro_dcat_ap_3 hvd          ; or your own chain; hvd after the DCAT-AP profile
ckanext.dcat.resource.inherit.license = true            ; recommended: a distribution without its own licence gets the dataset's
```

The tested plugin order is `hvd scheming_datasets dcat`; the only order that matters for the export is the profile chain (`hvd` after the DCAT-AP
profile, and after the registry's profile if you use one). `ckanext.dcat.schemas:presets.yaml` is only needed if your schema uses ckanext-dcat's presets.

The settings must be in `ckan.ini` before CKAN starts (Scheming reads its presets while the plugins load). In a schema:

```yaml
- field_name: hvd_category
  label: High-value dataset (HVD)
  preset: hvd_category
```

`ckanext/hvd/tests/fixtures/hvd_schema.yaml` (in a source checkout and in the wheel) is a small complete example schema.

## Options

Set these in `ckan.ini`; the first two can also be changed by a sysadmin on `/ckan-admin/config`.

| Option | Default | Meaning |
|---|---|---|
| `ckanext.hvd.require_precise_category` | `true` | refuse a category that has datasets under it when none of them is chosen; a sysadmin can change it on `/ckan-admin/config` |
| `ckanext.hvd.guidance_url` | empty | the full address (`http://` or `https://`) of your page about which datasets may be marked; linked from the form (also on `/ckan-admin/config`) |
| `ckanext.hvd.hidden_orders` | empty | EU order numbers (prefixes) of categories or datasets the form does not offer, for example `0602` to leave out the 25 inland waterways datasets that a catalogue without waterways cannot have; empty offers everything |

## Keeping the vocabulary current

`ckanext/hvd/vocabulary.json` is built from the EU vocabulary by `scripts/build_vocabulary.py` (network needed). Run it when the EU publishes a
new version (the file records the version and the date), review the diff and update the tests that count concepts. The hierarchy comes from EU's
order numbers: `01` a category, `0101` a dataset in it, `060201` a dataset in that.

## API, access and data

- `hvd_validate_dataset` (GET-able, `id`: the dataset's name or id) returns `{conforms, violations, warnings, infos}`, each finding
  `{severity, path, message, focus, value}`. Whoever may edit the dataset (CKAN's `package_update` permission) may call it; others get a 403, as from `package_update`. The check page
  (`/dataset/<id>/hvd-validate`) answers as CKAN's dataset page: 404 for a dataset the user may not read, 403 for one the user may read but not
  edit. It needs
  ckanext-dcat and pyshacl, otherwise it answers with a validation error that says so.
- The extension chains `package_update` to check all the resources of a dataset that becomes an HVD (see above), and, when distributions
  inherit the dataset's licence, a new licence against them; it changes nothing else.
- The value is stored in the dataset (field `hvd_category`, a JSON list of concept URIs). The extension keeps no tables and sends nothing over the
  network.
- What the page shows is what the export carries, with one deliberate difference: the form stores the category above a chosen dataset, the page shows
  both, and the export carries the most precise one only (HVD 3.0.1).

## Languages

English source texts, with Swedish catalogues (`sv` and `sv_SE`) in `ckanext/hvd/i18n`; the compiled `.mo` files are included, so nothing needs compiling to use them.
After editing a `.po`, recompile with `python -m babel.messages.frontend compile -d ckanext/hvd/i18n -D ckanext-hvd -l sv` (and `-l sv_SE`). The concept labels come from the EU vocabulary, in every
language it has (`scripts/build_vocabulary.py`), and need no catalogue. Tests check that every text is translated and every compiled catalogue is current.

## Uninstalling

Remove `hvd` from `ckan.plugins`, `ckanext.hvd:presets.json` from `scheming.presets`, `hvd` from `ckanext.dcat.rdf.profiles`, and the `hvd_category` field from
your schema, then restart CKAN. Existing values stay in the datasets (as `hvd_category` data); the rest is undone by the removal.

## Known limitations

- An HVD is not checked again when a data service in the registry changes later; its next save is.
- The Swedish texts for the SHACL findings cover the common findings only.
- Standalone data services (without a dataset) are not supported by ckanext-dcat.
- The form and its JavaScript have been checked in the markup only, not in every browser.
- The EU vocabulary (version 2.2) gives the dataset "Isolated dangers in the fairway/navigation channel under and above water" (060224)
  the same Croatian and Hungarian label as "Boundaries of the fairway/navigation channel" (060223). The extension shows the EU's labels as
  they are, so the two look alike in `hr` and `hu`; the URIs differ.

## Development and tests

See [TESTING.md](TESTING.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Test dependencies are in `dev-requirements.txt`. The suite needs a CKAN with
PostgreSQL, Solr and Redis; `test.ini` assumes CKAN's `test-core.ini` at a fixed relative path, so use the Docker run below unless you have adapted it. A reproducible run uses an isolated CKAN with PostgreSQL, Solr and Redis:

```
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
```

## Sources

[DCAT-AP HVD 3.0.1](https://semiceu.github.io/DCAT-AP/releases/3.0.1-hvd/), the EU [HVD category vocabulary](http://data.europa.eu/bna/asd487ae75),
[Commission Implementing Regulation (EU) 2023/138](http://data.europa.eu/eli/reg_impl/2023/138/oj), and as a national example the Swedish
[DCAT-AP-SE](https://docs.dataportal.se/dcat/) (chapter 14, high-value datasets).

## Licence

[MIT](LICENSE). Third-party material (SHACL shapes, vocabulary): [NOTICE](NOTICE).
