"""Configuration de la journalisation (module ``logging``).

Choix de conception : la bibliothèque elle-même ne configure *pas* le
logging quand on l'importe (seul un ``NullHandler`` est posé dans
``__init__.py``). C'est la règle recommandée pour une bibliothèque : ce
n'est pas à elle d'imposer des fichiers sur le disque à l'application qui
l'utilise. L'application appelle :func:`setup_logging` si elle veut
activer les fichiers de logs demandés par le projet.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "bujo"
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"

# Attribut posé sur nos handlers pour pouvoir les reconnaître (et eux
# seulement) quand on veut les retirer, sans toucher au NullHandler ni
# aux handlers ajoutés par l'application.
_MARKER = "_bujo_handler"

_MAX_BYTES = 1_000_000  # rotation à 1 Mo pour ne pas remplir le disque
_BACKUP_COUNT = 3


def setup_logging(
    log_dir: str | Path = "logs", console: bool = False
) -> Path:
    """Active les fichiers de logs de la bibliothèque.

    Crée deux fichiers dans ``log_dir`` :

    - ``debug.log`` : tous les messages, à partir de DEBUG ;
    - ``error.log`` : uniquement ERROR et CRITICAL.

    Peut être appelée plusieurs fois sans dupliquer les messages.

    :param log_dir: dossier des fichiers (créé s'il n'existe pas).
    :param console: si vrai, affiche aussi les messages INFO+ à l'écran.
    :return: le chemin du dossier de logs.
    """
    teardown_logging()  # rend l'appel idempotent
    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(LOG_FORMAT)

    handlers: list[logging.Handler] = [
        _file_handler(directory / "debug.log", logging.DEBUG),
        _file_handler(directory / "error.log", logging.ERROR),
    ]
    if console:
        stream = logging.StreamHandler()
        stream.setLevel(logging.INFO)
        handlers.append(stream)

    for handler in handlers:
        handler.setFormatter(formatter)
        setattr(handler, _MARKER, True)
        logger.addHandler(handler)
    logger.debug("Logging initialisé dans %s", directory.resolve())
    return directory


def teardown_logging() -> None:
    """Retire et ferme les handlers créés par :func:`setup_logging`.

    Utile en fin de programme et surtout dans les tests : sous Windows,
    un fichier de log resté ouvert empêche de supprimer le dossier
    temporaire.
    """
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        if getattr(handler, _MARKER, False):
            logger.removeHandler(handler)
            handler.close()


def _file_handler(path: Path, level: int) -> logging.Handler:
    """Crée un handler de fichier avec rotation au niveau voulu."""
    handler = RotatingFileHandler(
        path,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setLevel(level)
    return handler
