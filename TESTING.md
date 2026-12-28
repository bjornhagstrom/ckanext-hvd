# Test strategy

The extension stores a category on the dataset, checks it when the dataset is saved, and writes it in the DCAT export. The tests therefore cover the
form, the validators, the export and the SHACL check, in a real CKAN.

## Automated suite

| Area | Assertions |
| --- | --- |
| Vocabulary | The EU vocabulary loads (6 categories, 90 datasets) with every concept in all 26 languages, parents are found, `hidden_orders` hides what it names and nothing by default. Names follow the page's language, then `ckan.locale_default`, then English, also without a page (MCP, command line); `pt_BR` uses `pt`, `no` uses `nb`; any language can be asked for. |
| Building the vocabulary | `scripts/build_vocabulary.py` (with made-up rows, no network) turns the query's rows into the vocabulary, and stops without touching the file on no concepts, fewer concepts than the vocabulary has, a missing EU language, order number, parent or label, a shared order number, two labels in one language, a language tag with a region or two versions. |
| Value | Choosing a dataset also stores its category; repeats and order do not matter; an unknown value is refused with a message that names it. |
| Most precise category | A category with datasets under it needs one, unless a sysadmin has switched the requirement off (also through CKAN's configuration page); a value in the configuration file survives CKAN's reset of editable options. |
| Licence | Only what the export gives as CC0 or CC BY 4.0: CKAN's `cc-zero`, Creative Commons', SPDX's and the EU's addresses, not CKAN's unversioned `cc-by`; a distribution's own licence must be an address; a distribution without one needs one unless ckanext-dcat passes on the dataset's, and then a new dataset licence is checked against it; the message names the portal's licences that can be used; not judged for a dataset that is not an HVD. |
| Data services | Name, an endpoint address, API description and documentation page (the last three web addresses) are needed for an HVD; addresses and e-mail must be writable in RDF; a dataset that becomes an HVD is checked although only the category changed. |
| Registry | With ckanext-data-service-registry the services a resource points at are checked the same way; without it nothing changes. These tests are skipped (the module is) unless that extension is installed in the test image. |
| Export | `applicableLegislation` and `hvdCategory` on the dataset and its distributions; the most precise category only; the service gets the legislation, the categories, `servesDataset`, the contact point and a licence; a service shared by two HVDs serves both in the catalogue export; nothing for a dataset that is not an HVD. |
| SHACL check | A complete HVD has no violation; each missing part is reported with a text in the page's language; with the requirement off the category finding is a warning that says it is still required. Tests that need pyshacl are skipped without it. |
| Pages | The form has the checkbox, the lists and the notice; the dataset page shows the badge and, for an editor, the link to the check; the check page shows the result to an editor, 404 to one who may not read the dataset (403 and the login with `ckan.auth.reveal_private_datasets`); the configuration page has the options. |
| Translations | Every extracted text is translated in `sv` and `sv_SE`; the catalogues are identical and compiled. |

The supported, reproducible run builds an isolated CKAN environment with PostgreSQL, Solr and Redis. The CKAN release line and the versions of
ckanext-scheming and ckanext-dcat are build arguments:

```
# CKAN 2.12 (the default)
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
docker compose -f docker-compose.test.yml down -v

# CKAN 2.11 (the newest patch), or a specific release such as the oldest supported, 2.11.1
CKAN_VERSION=2.11.1 SOLR_VERSION=2.11 docker compose -p hvd-tests-2111 -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
CKAN_VERSION=2.11.1 SOLR_VERSION=2.11 docker compose -p hvd-tests-2111 -f docker-compose.test.yml down -v

# CKAN 2.10 (the newest patch)
CKAN_VERSION=2.10 SOLR_VERSION=2.10 docker compose -p hvd-tests-210 -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
CKAN_VERSION=2.10 SOLR_VERSION=2.10 docker compose -p hvd-tests-210 -f docker-compose.test.yml down -v
```

On an older CKAN 2.11 image set `EXTENSION_INSTALL_FLAG=` (empty) for a regular, non-editable install.

## Not covered

- A browser: the form's JavaScript (`assets/js/hvd.js`) and the layout are not tested automatically.
- Python versions other than those of the CKAN images (3.10 on 2.10 and 2.11, 3.14 on 2.12).
- Real HVD catalogues: the SHACL check is a structural check of the export, not a legal assessment.
