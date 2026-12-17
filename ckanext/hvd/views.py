"""/dataset/<id>/hvd-validate: the check of one dataset as a page."""
import ckan.plugins.toolkit as toolkit
from flask import Blueprint

blueprint = Blueprint("hvd", __name__)


def validate(id):
    context = {"user": toolkit.c.user}
    try:
        package = toolkit.get_action("package_show")(context, {"id": id})
        result = toolkit.get_action("hvd_validate_dataset")(context, {"id": id})
        error = ""
    except toolkit.NotAuthorized:
        return toolkit.abort(403, toolkit._("Not authorised to check this dataset"))
    except toolkit.ObjectNotFound:
        return toolkit.abort(404, toolkit._("Dataset not found"))
    except toolkit.ValidationError as exc:
        package = toolkit.get_action("package_show")(context, {"id": id})
        result, error = None, "; ".join(m for messages in exc.error_dict.values() for m in messages)
    return toolkit.render("hvd/validate.html", {"pkg_dict": package, "result": result, "error": error})


blueprint.add_url_rule("/dataset/<id>/hvd-validate", view_func=validate)
