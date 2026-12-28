"""/dataset/<id>/hvd-validate: the check of one dataset as a page."""
import ckan.plugins.toolkit as toolkit
from flask import Blueprint

blueprint = Blueprint("hvd", __name__)


def _not_readable(id):
    """As CKAN's dataset page (ckan/views/dataset.py, read): a dataset the user may not read answers as one that does not exist,
    so that the page does not tell that a private dataset is there, unless ckan.auth.reveal_private_datasets says to tell: then a
    signed-in user gets 403 and a visitor is sent to the login."""
    if toolkit.asbool(toolkit.config.get("ckan.auth.reveal_private_datasets")):
        if toolkit.current_user.is_authenticated:
            return toolkit.abort(403, toolkit._("Not authorised to check this dataset"))
        return toolkit.redirect_to("user.login", came_from=toolkit.url_for("hvd.validate", id=id))
    return toolkit.abort(404, toolkit._("Dataset not found or you have no permission to view it"))


def validate(id):
    context = {"user": toolkit.c.user}
    try:
        package = toolkit.get_action("package_show")(dict(context), {"id": id})
    except toolkit.ObjectNotFound:
        return toolkit.abort(404, toolkit._("Dataset not found or you have no permission to view it"))
    except toolkit.NotAuthorized:
        return _not_readable(id)
    try:
        result = toolkit.get_action("hvd_validate_dataset")(dict(context), {"id": id})
        error = ""
    except toolkit.NotAuthorized:
        # The user can read the dataset, so saying that it may not be checked tells nothing new.
        return toolkit.abort(403, toolkit._("Not authorised to check this dataset"))
    except toolkit.ObjectNotFound:
        return toolkit.abort(404, toolkit._("Dataset not found or you have no permission to view it"))
    except toolkit.ValidationError as exc:
        result, error = None, "; ".join(m for messages in exc.error_dict.values() for m in messages)
    return toolkit.render("hvd/validate.html", {"pkg_dict": package, "result": result, "error": error})


blueprint.add_url_rule("/dataset/<id>/hvd-validate", view_func=validate)
