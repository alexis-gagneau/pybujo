"""Vérifie qu'un tag Git correspond à la version du package.

Utilisé par le pipeline de déploiement : on refuse de publier si le tag
``v1.2.3`` ne correspond pas à ``__version__ = "1.2.3"``. Ça évite
l'erreur classique d'oublier de changer la version avant de taguer (PyPI
refuse de toute façon de republier une version existante).

Le script ne *importe* pas le package : il lit le fichier source, pour
fonctionner avant toute installation.

Usage : ``python scripts/check_tag.py v1.0.0``

Il écrit ``version=...`` et ``final=true|false`` sur la sortie standard
(format de ``$GITHUB_OUTPUT``) et les erreurs sur la sortie d'erreur.
``final`` est vrai pour une version stable (``X.Y.Z``) et faux pour une
préversion (``1.0.0rc1``) : celles-ci ne vont que sur TestPyPI.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INIT_FILE = ROOT / "bujo" / "__init__.py"

_VERSION_RE = re.compile(r'^__version__\s*=\s*"([^"]+)"', re.MULTILINE)
_FINAL_RE = re.compile(r"^\d+\.\d+\.\d+$")


def read_version(init_file: Path = INIT_FILE) -> str:
    """Lit ``__version__`` dans un fichier source sans l'importer.

    :param init_file: chemin du fichier ``__init__.py`` du package.
    :return: la version, par exemple ``"1.0.0"``.
    :raises ValueError: si aucune version n'est trouvée.
    """
    match = _VERSION_RE.search(init_file.read_text(encoding="utf-8"))
    if match is None:
        raise ValueError(f"Aucune __version__ trouvée dans {init_file}.")
    return match.group(1)


def check_tag(tag: str, version: str) -> None:
    """Compare un tag ``vX.Y.Z`` à une version.

    :param tag: le tag Git, avec le préfixe ``v``.
    :param version: la version du package.
    :raises ValueError: si le tag est mal formé ou ne correspond pas.
    """
    if not tag.startswith("v"):
        raise ValueError(f"Le tag {tag!r} doit commencer par 'v'.")
    if tag[1:] != version:
        raise ValueError(
            f"Le tag {tag!r} ne correspond pas à la version du package "
            f"({version!r}). Changez __version__ ou le tag."
        )


def is_final(version: str) -> bool:
    """Vrai pour une version stable ``X.Y.Z`` (pas une préversion)."""
    return _FINAL_RE.match(version) is not None


def main(argv: list[str]) -> int:
    """Point d'entrée en ligne de commande.

    :param argv: les arguments (le tag attendu en premier).
    :return: le code de sortie (0 si tout va bien).
    """
    if len(argv) != 2:
        print("Usage : check_tag.py vX.Y.Z", file=sys.stderr)
        return 2
    try:
        version = read_version()
        check_tag(argv[1], version)
    except ValueError as error:
        print(f"ERREUR : {error}", file=sys.stderr)
        return 1
    print(f"version={version}")
    print(f"final={str(is_final(version)).lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
