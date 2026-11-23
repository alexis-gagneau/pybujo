"""Configuration de Sphinx."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

project = "bujo"
author = "Équipe bujo"
release = "0.2.0"
language = "fr"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.viewcode",
]
autodoc_member_order = "bysource"
html_theme = "alabaster"
