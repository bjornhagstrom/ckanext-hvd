import re
from pathlib import Path

from setuptools import find_namespace_packages, setup

HERE = Path(__file__).parent
REPOSITORY = "https://github.com/bjornhagstrom/ckanext-hvd/blob/main/"


def long_description():
    """The README for PyPI, with links that work outside the repository."""
    text = (HERE / "README.md").read_text(encoding="utf-8")
    return re.sub(r"(?<!!)\[([^\]]*)\]\((?!https?://|#|mailto:)([^)]+)\)", lambda m: "[" + m.group(1) + "](" + REPOSITORY + m.group(2) + ")", text)


setup(
    name="ckanext-hvd",
    version="0.3.0",
    description="High-value datasets (HVD) in CKAN: a form field with the EU category vocabulary, a display, and the DCAT markers",
    long_description=long_description(),
    long_description_content_type="text/markdown",
    author="Bjorn Hagstrom",
    author_email="bjorn@hagstrom.nu",
    packages=find_namespace_packages(include=["ckanext", "ckanext.*"]),
    # The legacy declaration of the ckanext namespace, as CKAN and most extensions have it: the wheel then installs a
    # -nspkg.pth file that adds this package's directory to ckanext's path. Without it, a CKAN whose ckanext/__init__.py uses
    # pkg_resources.declare_namespace (setuptools before 81) does not see the package unless another extension declares it.
    namespace_packages=["ckanext"],
    include_package_data=True,
    url="https://github.com/bjornhagstrom/ckanext-hvd",
    project_urls={"Source": "https://github.com/bjornhagstrom/ckanext-hvd", "Issues": "https://github.com/bjornhagstrom/ckanext-hvd/issues", "Changelog": "https://github.com/bjornhagstrom/ckanext-hvd/blob/main/CHANGELOG.md"},
    license="MIT",
    python_requires=">=3.10",
    classifiers=[
        "Development Status :: 4 - Beta",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.14",
    ],
    install_requires=["rdflib>=6.1.1"],
    extras_require={"validation": ["pyshacl>=0.30"], "dcat": ["ckanext-dcat>=2.4"]},
    entry_points={
        "ckan.plugins": ["hvd=ckanext.hvd.plugin:HvdPlugin"],
        "ckan.rdf.profiles": ["hvd=ckanext.hvd.profiles:HVDProfile"],
    },
)
