"""Minimal stand-ins for CKAN's own custom Jinja2 tags, for `pybabel extract` only.

`pybabel extract` runs against a plain Jinja2 environment with no CKAN installed. CKAN registers real implementations of the
`{% asset %}`, `{% snippet %}` and `{% ckan_extends %}` tags at start-up; without them Jinja2's parser raises on a template that uses
one, and Babel's extractor swallows that error and returns no messages for the file. These shims are never rendered, only parsed:
each consumes the tokens up to the closing `%}` and emits a no-op node. Referenced from babel.cfg. Add a shim here if a new custom CKAN
tag makes a template's strings disappear from the catalogue (`tests/test_i18n.py` checks that every extracted string is translated).
"""

from jinja2 import nodes
from jinja2.ext import Extension


class _SkipTagExtension(Extension):
    """Consume every token up to the tag's closing `%}` and emit
    nothing. Works regardless of the tag's actual argument grammar
    (positional args, kwargs, none at all) since it never tries to
    parse an expression -- it only cares about finding the block end."""

    def parse(self, parser):
        token = next(parser.stream)
        while parser.stream.current.type != "block_end":
            next(parser.stream)
        return nodes.Output([], lineno=token.lineno)


class AssetShim(_SkipTagExtension):
    tags = {"asset"}


class SnippetShim(_SkipTagExtension):
    tags = {"snippet"}


class CkanExtendsShim(_SkipTagExtension):
    tags = {"ckan_extends"}
