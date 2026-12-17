import os

import ckan.plugins as plugins
import ckan.plugins.toolkit as toolkit

from ckanext.hvd import actions, helpers, settings, validators, views


@toolkit.blanket.config_declarations
class HvdPlugin(plugins.SingletonPlugin):
    """High-value datasets: a ckanext-scheming field type, helpers, and a DCAT profile (profiles.py)."""

    plugins.implements(plugins.IConfigurer)
    plugins.implements(plugins.ITemplateHelpers)
    plugins.implements(plugins.IValidators)
    plugins.implements(plugins.ITranslation)
    plugins.implements(plugins.IActions)
    plugins.implements(plugins.IAuthFunctions)
    plugins.implements(plugins.IBlueprint)

    def update_config(self, config):
        toolkit.add_template_directory(config, "templates")
        toolkit.add_resource("assets", "hvd")

    def update_config_schema(self, schema):
        return settings.update_config_schema(schema)

    def get_helpers(self):
        return {name: getattr(helpers, name) for name in (
            "hvd_selected", "hvd_form_options", "hvd_not_offered", "hvd_label", "hvd_display", "hvd_category_labels",
            "hvd_precise_required", "hvd_guidance_url")}

    def get_actions(self):
        return {"hvd_validate_dataset": actions.hvd_validate_dataset, "package_update": actions.package_update}

    def get_auth_functions(self):
        return {"hvd_validate_dataset": actions.hvd_validate_dataset_auth}

    def get_blueprint(self):
        return views.blueprint

    def get_validators(self):
        return {"hvd_category": validators.hvd_category, "hvd_data_services": validators.hvd_data_services,
                "hvd_licence": validators.hvd_licence}

    # ITranslation: English is the source language; the Swedish catalogue is compiled from i18n/sv.
    def i18n_directory(self):
        return os.path.join(os.path.dirname(__file__), "i18n")

    def i18n_locales(self):
        return ["sv", "sv_SE"]

    def i18n_domain(self):
        return "ckanext-hvd"
