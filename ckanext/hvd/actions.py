"""The action and the authorisation for checking a dataset against the DCAT-AP HVD shapes."""
import ckan.plugins.toolkit as toolkit

from ckanext.hvd import validation, validators, vocabulary
from ckanext.hvd.localization import _


@toolkit.side_effect_free
def hvd_validate_dataset(context, data_dict):
    """Check a dataset's DCAT export against the DCAT-AP HVD 3.0.1 SHACL shapes.

    :param id: the dataset's name or id
    :returns: {conforms, violations, warnings, infos}, each finding {severity, path, message, focus, value}
    """
    dataset_id = toolkit.get_or_bust(data_dict, "id")
    toolkit.check_access("hvd_validate_dataset", context, {"id": dataset_id})
    try:
        return validation.validate_dataset(dataset_id, context)
    except validation.ValidatorUnavailable:
        raise toolkit.ValidationError({"id": [_("The checker needs pyshacl. Install ckanext-hvd[validation].")]})
    except validation.ExportUnavailable:
        raise toolkit.ValidationError({"id": [_("The checker needs ckanext-dcat with the dcat plugin enabled.")]})


def hvd_validate_dataset_auth(context, data_dict):
    """Whoever may edit the dataset may check it."""
    try:
        toolkit.check_access("package_update", dict(context), {"id": (data_dict or {}).get("id")})
    except toolkit.NotAuthorized:
        return {"success": False}
    return {"success": True}


@toolkit.chained_action
def package_update(original_action, context, data_dict):
    """CKAN validates only the resources that changed, so a dataset that becomes an HVD (a category added to the dataset alone)
    would keep its resources unchecked. When a dataset becomes an HVD, check the resources it ends up with, after CKAN's own check that
    the user may edit the dataset: the resources are read with ignore_auth, and the messages name their licences and services.
    A dataset that already is an HVD is left to the validators, which judge what changes: an editor can then correct an older HVD
    one resource at a time, as each save checks only that resource. Only a new licence on the dataset is checked against the
    distributions that inherit it, since what they are exported with changes although they do not."""
    name_or_id = data_dict.get("id") or data_dict.get("name")
    if validators.as_list(data_dict.get("hvd_category")) and name_or_id:
        # As CKAN's package_update: the dataset named by id or name, not a package another call left in the context.
        own = {key: value for key, value in context.items() if key != "package"}
        toolkit.check_access("package_update", dict(own), dict(data_dict, id=name_or_id))
        try:
            stored = toolkit.get_action("package_show")(dict(own, ignore_auth=True), {"id": name_or_id})
        except toolkit.ObjectNotFound:
            stored = {}
        categories = validators.as_list(data_dict.get("hvd_category"))
        resources = data_dict["resources"] if "resources" in data_dict else (stored or {}).get("resources", [])
        if not all(vocabulary.get(uri) for uri in categories):
            pass   # an unknown category: the field's own validator says so
        elif stored and not validators.as_list(stored.get("hvd_category")):
            # The stored type first, for the labels in the message: CKAN keeps a dataset's type whatever the call says.
            problems = validators.package_problems(dict(data_dict, resources=resources, type=stored.get("type") or data_dict.get("type")))
            if problems:
                raise toolkit.ValidationError({"hvd_category": problems})
        elif stored and validators.inherits_licence() and "license_id" in data_dict and data_dict.get("license_id") != stored.get("license_id"):
            # Only when the distributions inherit it: otherwise the dataset's licence is checked by its own validator, and theirs on their own.
            # A new licence on the dataset changes what the distributions that inherit it are exported with, though they did not change.
            inheriting = [(i, "") for i, r in enumerate(resources) if not str(r.get("license") or "").strip()]
            problems = [message if index is None else _("Resource {resource}: {problem}").format(resource=index + 1, problem=message)
                        for index, message in validators.licence_problems(data_dict.get("license_id"), inheriting)]
            if problems:
                raise toolkit.ValidationError({"license_id": problems})
    return original_action(context, data_dict)
