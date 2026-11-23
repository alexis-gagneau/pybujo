"""Écriture de fichiers de façon sûre.

Un journal personnel est une donnée privée et précieuse. Deux risques
à éviter quand on l'enregistre :

- **fichier corrompu** si le programme plante en pleine écriture. On
  écrit donc dans un fichier temporaire, puis on le renomme d'un coup
  (``os.replace`` est atomique) : on a toujours soit l'ancienne version,
  soit la nouvelle, jamais une version à moitié écrite ;
- **fichier lisible par tous** les utilisateurs de la machine. Les
  sauvegardes sont créées avec les droits ``600`` (propriétaire seul).
"""

from __future__ import annotations

import contextlib
import logging
import os
import tempfile
from pathlib import Path

from bujo.exceptions import StorageError

logger = logging.getLogger(__name__)


def atomic_write_text(
    path: str | Path, content: str, private: bool = True
) -> Path:
    """Écrit un fichier texte UTF-8 de façon atomique.

    :param path: fichier à écrire (les dossiers manquants sont créés).
    :param content: le texte à écrire.
    :param private: si vrai, droits ``600`` ; sinon ``644`` (utile pour
        un export Markdown qu'on veut partager).
    :return: le chemin écrit.
    :raises StorageError: si l'écriture est impossible.
    """
    target = Path(path)
    tmp_name: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        # Le fichier temporaire est dans le *même dossier* que la cible :
        # os.replace n'est atomique que sur un même système de fichiers.
        fd, tmp_name = tempfile.mkstemp(
            dir=target.parent, prefix=target.name + ".", suffix=".tmp"
        )
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        # mkstemp crée déjà le fichier en 600 ; on ne change que si on
        # veut un fichier partageable.
        if not private:
            os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, target)
    except OSError as exc:
        if tmp_name is not None:
            with contextlib.suppress(OSError):
                os.unlink(tmp_name)
        logger.error("Écriture impossible dans %s : %s", target, exc)
        raise StorageError(
            f"Écriture impossible dans {target} : {exc}"
        ) from exc
    logger.debug("Fichier écrit : %s", target)
    return target
