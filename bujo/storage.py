"""Sauvegarde et rechargement du journal au format JSON.

Pourquoi JSON et pas ``pickle`` : un fichier pickle peut exécuter du
code arbitraire quand on le charge. Pour un journal qu'on peut
échanger, synchroniser ou récupérer d'une sauvegarde, c'est inacceptable.
JSON ne contient que des données, et on les revalide une par une au
chargement : **un fichier n'est jamais cru sur parole**.

Format (version 1)::

    {
      "format": "bujo-journal",
      "version": 1,
      "collections": [{"name": "...", "description": "...",
                       "created_at": "..."}],
      "entries": [{"type": "task", "id": "...", "name": "...", ...}]
    }

Le numéro de version permet de faire évoluer le format plus tard sans
casser les anciennes sauvegardes.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from bujo.collection import Collection
from bujo.entries import Entry, Event, Note, Task, TaskState
from bujo.exceptions import BujoError, InvalidFileFormatError, StorageError
from bujo.fileio import atomic_write_text
from bujo.journal import Journal
from bujo.signifiers import Signifier

logger = logging.getLogger(__name__)

FORMAT_NAME = "bujo-journal"
FORMAT_VERSION = 1

# Garde-fou : on refuse de lire un fichier démesuré. Un journal même très
# rempli reste très loin de 10 Mo ; au-delà, c'est soit une erreur, soit
# un fichier malveillant qui chercherait à saturer la mémoire.
MAX_FILE_BYTES = 10 * 1024 * 1024


# ----------------------------------------------------------------------
# Écriture
# ----------------------------------------------------------------------


def journal_to_dict(journal: Journal) -> dict[str, Any]:
    """Convertit un journal en dictionnaire prêt pour ``json.dumps``.

    :param journal: le journal à convertir.
    :return: un dictionnaire ne contenant que des types JSON.
    """
    return {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "collections": [
            {
                "name": c.name,
                "description": c.description,
                "created_at": c.created_at.isoformat(),
            }
            for c in journal.collections()
        ],
        "entries": [_entry_to_dict(e) for e in journal.get_entries()],
    }


def _entry_to_dict(entry: Entry) -> dict[str, Any]:
    """Convertit une entrée en dictionnaire JSON."""
    data: dict[str, Any] = {
        "type": entry.kind,
        "id": entry.id,
        "name": entry.name,
        "description": entry.description,
        "log_date": entry.log_date.isoformat(),
        "created_at": entry.created_at.isoformat(),
        # Ordre fixe (celui de l'énumération) : deux sauvegardes du même
        # journal sont identiques, ce qui aide pour git et les tests.
        "signifiers": [s.symbol for s in Signifier if s in entry.signifiers],
        "collection": entry.collection,
    }
    if isinstance(entry, Task):
        data["state"] = entry.state.value
    if isinstance(entry, Event):
        data["event_date"] = entry.event_date.isoformat()
        data["event_time"] = (
            None if entry.event_time is None else entry.event_time.isoformat()
        )
    return data


def save_journal(journal: Journal, path: str | Path) -> Path:
    """Enregistre le journal dans un fichier JSON (droits 600).

    L'écriture est atomique : en cas de plantage, l'ancienne sauvegarde
    n'est pas abîmée.

    :param journal: le journal à enregistrer.
    :param path: le fichier de destination.
    :return: le chemin écrit.
    :raises StorageError: si l'écriture est impossible.
    """
    text = json.dumps(
        journal_to_dict(journal), ensure_ascii=False, indent=2
    )
    written = atomic_write_text(path, text + "\n", private=True)
    logger.info("Journal sauvegardé : %s (%d entrées)", written, len(journal))
    return written


# ----------------------------------------------------------------------
# Lecture
# ----------------------------------------------------------------------


def load_journal(
    path: str | Path,
    today_provider: Callable[[], date] = date.today,
) -> Journal:
    """Recharge un journal depuis un fichier JSON.

    :param path: le fichier à lire.
    :param today_provider: fonction donnant la date du jour, transmise
        au journal créé.
    :return: le journal reconstruit.
    :raises StorageError: si le fichier est illisible ou trop gros.
    :raises InvalidFileFormatError: si son contenu n'est pas valide.
    """
    try:
        journal = _read_journal(Path(path), today_provider)
    except StorageError as exc:
        # InvalidFileFormatError hérite de StorageError : un seul
        # endroit pour tracer tous les échecs de chargement.
        logger.error("Chargement impossible : %s", exc)
        raise
    logger.info("Journal chargé : %s (%d entrées)", path, len(journal))
    return journal


def _read_journal(
    source: Path, today_provider: Callable[[], date]
) -> Journal:
    """Lit, décode et valide le fichier (sans journalisation)."""
    try:
        if source.stat().st_size > MAX_FILE_BYTES:
            raise StorageError(
                f"Fichier trop volumineux (> {MAX_FILE_BYTES} octets) : "
                f"{source}."
            )
        text = source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise StorageError(f"Lecture impossible de {source} : {exc}") from exc
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, RecursionError) as exc:
        # RecursionError : un JSON très profondément imbriqué.
        raise InvalidFileFormatError(
            f"JSON invalide dans {source} : {exc}"
        ) from exc
    return journal_from_dict(data, today_provider)


def journal_from_dict(
    data: Any,
    today_provider: Callable[[], date] = date.today,
) -> Journal:
    """Reconstruit un journal à partir d'un dictionnaire (déjà décodé).

    Toutes les données sont revalidées : types, formats de date, états,
    signifiants, doublons d'identifiants, collections inexistantes.

    :raises InvalidFileFormatError: au moindre problème, avec la
        position de l'élément fautif.
    """
    if not isinstance(data, dict):
        raise InvalidFileFormatError(
            "La racine du fichier doit être un objet."
        )
    if data.get("format") != FORMAT_NAME:
        raise InvalidFileFormatError(
            f"Ce fichier n'est pas une sauvegarde {FORMAT_NAME!r}."
        )
    if data.get("version") != FORMAT_VERSION:
        raise InvalidFileFormatError(
            f"Version non supportée : {data.get('version')!r} "
            f"(attendue : {FORMAT_VERSION})."
        )
    journal = Journal(today_provider=today_provider)
    for index, raw in enumerate(_list(data, "collections", "racine")):
        where = f"collections[{index}]"
        collection = _collection_from_dict(raw, where)
        try:
            journal.add_collection(collection)
        except BujoError as exc:
            raise InvalidFileFormatError(f"{where} : {exc}") from exc
    for index, raw in enumerate(_list(data, "entries", "racine")):
        where = f"entries[{index}]"
        entry = _entry_from_dict(raw, where)
        try:
            journal.add_entry(entry)
        except BujoError as exc:
            raise InvalidFileFormatError(f"{where} : {exc}") from exc
    return journal


def _collection_from_dict(raw: Any, where: str) -> Collection:
    """Reconstruit une collection en validant chaque champ."""
    obj = _object(raw, where)
    name = _text(obj, "name", where)
    description = _text(obj, "description", where, optional=True)
    created_at = _datetime(obj, "created_at", where)
    try:
        return Collection(name, description, created_at=created_at)
    except (BujoError, ValueError) as exc:
        raise InvalidFileFormatError(f"{where} : {exc}") from exc


def _entry_from_dict(raw: Any, where: str) -> Entry:
    """Reconstruit une entrée en validant chaque champ."""
    obj = _object(raw, where)
    kind = _text(obj, "type", where)
    if kind not in ("task", "event", "note"):
        raise InvalidFileFormatError(f"{where} : type inconnu {kind!r}.")
    # Tous les champs sont lus (et typés) *avant* de construire l'objet :
    # les erreurs de structure sont ainsi distinguées des erreurs de
    # valeur (date impossible, nom vide...) levées par le modèle.
    entry_id = _text(obj, "id", where)
    name = _text(obj, "name", where)
    description = _text(obj, "description", where, optional=True)
    log_date = _text(obj, "log_date", where)
    created_at = _datetime(obj, "created_at", where)
    signifiers = _text_list(obj, "signifiers", where)
    collection = _text(obj, "collection", where, nullable=True)
    common: dict[str, Any] = {
        "entry_id": entry_id,
        "created_at": created_at,
        "signifiers": signifiers,
        "collection": collection,
    }
    try:
        if kind == "task":
            state = TaskState(_text(obj, "state", where))
            return Task(name, log_date, description, state=state, **common)
        if kind == "event":
            return Event(
                name,
                log_date,
                _text(obj, "event_date", where),
                _text(obj, "event_time", where, nullable=True),
                description,
                **common,
            )
        return Note(name, log_date, description, **common)
    except InvalidFileFormatError:
        raise
    except (BujoError, ValueError) as exc:
        raise InvalidFileFormatError(f"{where} : {exc}") from exc


# ----------------------------------------------------------------------
# Petits utilitaires de validation de structure
# ----------------------------------------------------------------------


def _object(raw: Any, where: str) -> dict[str, Any]:
    """Vérifie qu'une valeur est un objet JSON (dictionnaire)."""
    if not isinstance(raw, dict):
        raise InvalidFileFormatError(f"{where} : un objet est attendu.")
    return raw


def _list(data: dict[str, Any], key: str, where: str) -> list[Any]:
    """Lit une liste obligatoire."""
    value = data.get(key)
    if not isinstance(value, list):
        raise InvalidFileFormatError(
            f"{where} : le champ {key!r} doit être une liste."
        )
    return value


def _text(
    obj: dict[str, Any],
    key: str,
    where: str,
    optional: bool = False,
    nullable: bool = False,
) -> Any:
    """Lit un champ texte.

    :param optional: si le champ est absent, retourne ``""``.
    :param nullable: si le champ est absent ou ``null``, retourne None.
    """
    value = obj.get(key)
    if value is None:
        if nullable:
            return None
        if optional:
            return ""
        raise InvalidFileFormatError(f"{where} : champ {key!r} manquant.")
    if not isinstance(value, str):
        raise InvalidFileFormatError(
            f"{where} : le champ {key!r} doit être un texte."
        )
    return value


def _text_list(obj: dict[str, Any], key: str, where: str) -> list[str]:
    """Lit une liste de textes (absente = liste vide)."""
    value = obj.get(key, [])
    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise InvalidFileFormatError(
            f"{where} : le champ {key!r} doit être une liste de textes."
        )
    return value


def _datetime(obj: dict[str, Any], key: str, where: str) -> datetime:
    """Lit une date-heure ISO obligatoire."""
    text = _text(obj, key, where)
    try:
        return datetime.fromisoformat(text)
    except ValueError as exc:
        raise InvalidFileFormatError(
            f"{where} : date-heure invalide dans {key!r} : {text!r}."
        ) from exc
