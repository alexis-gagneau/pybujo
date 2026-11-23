"""Recherche d'entrées par critères combinés.

Tous les critères fournis sont combinés avec un **ET** : une entrée doit
les satisfaire tous. Un critère omis (``None``) n'est pas appliqué.

Choix de conception : la recherche est une fonction pure qui prend une
liste d'entrées, pas une méthode collée au journal. Elle se teste donc
sans journal, et pourra être réutilisée telle quelle si la persistance
passe un jour à une base de données.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from datetime import date

from bujo.entries import Entry, Task, TaskState
from bujo.exceptions import InvalidDateError, InvalidSearchError
from bujo.signifiers import Signifier, to_signifier
from bujo.validators import to_date

VALID_KINDS = frozenset({"task", "event", "note"})


def normalize_text(text: str) -> str:
    """Normalise un texte pour comparer sans tenir compte de la casse
    ni des accents ("Idée" et "idee" sont équivalents).

    :param text: le texte à normaliser.
    :return: le texte en minuscules, sans accents.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.casefold()


def _as_list(value: object) -> list:
    """Transforme une valeur seule ou un itérable en liste."""
    if isinstance(value, (str, Signifier, TaskState)):
        return [value]
    return list(value)  # type: ignore[call-overload]


def _to_state(value: TaskState | str) -> TaskState:
    """Convertit une valeur en ``TaskState`` ou lève InvalidSearchError."""
    if isinstance(value, TaskState):
        return value
    try:
        return TaskState(value)
    except ValueError as exc:
        raise InvalidSearchError(f"État inconnu : {value!r}.") from exc


def search_entries(
    entries: Iterable[Entry],
    *,
    kinds: Iterable[str] | str | None = None,
    signifiers: Iterable[Signifier | str] | Signifier | str | None = None,
    states: Iterable[TaskState | str] | TaskState | str | None = None,
    start: date | str | None = None,
    end: date | str | None = None,
    keyword: str | None = None,
    collection: str | None = None,
) -> list[Entry]:
    """Filtre des entrées selon des critères combinés (ET).

    :param entries: les entrées dans lesquelles chercher.
    :param kinds: un ou plusieurs types (``"task"``, ``"event"``,
        ``"note"``) ; l'entrée doit avoir l'un d'eux.
    :param signifiers: signifiant(s) ; l'entrée doit les avoir **tous**.
    :param states: état(s) de tâche ; l'entrée doit être une tâche dans
        l'un de ces états (les événements et notes sont donc exclus).
    :param start: début de période (inclus), sur la date du log.
    :param end: fin de période (incluse), sur la date du log.
    :param keyword: mot(s)-clé(s) ; chacun doit apparaître dans le nom
        ou la description, sans tenir compte de la casse ni des accents.
    :param collection: nom de collection (casse ignorée).
    :return: les entrées trouvées, classées par date de log (à date
        égale, dans l'ordre d'origine).
    :raises InvalidSearchError: si un critère est invalide.
    :raises InvalidDateError: si une date est invalide ou si ``start``
        est postérieur à ``end``.
    :raises InvalidSignifierError: si un signifiant est inconnu.
    """
    # Toute la validation est faite *avant* de parcourir les entrées :
    # une erreur de critère est signalée même si la liste est vide.
    wanted_kinds = None
    if kinds is not None:
        wanted_kinds = set(_as_list(kinds))
        unknown = wanted_kinds - VALID_KINDS
        if unknown:
            raise InvalidSearchError(
                f"Type(s) d'entrée inconnu(s) : {sorted(map(str, unknown))}."
            )
    wanted_signifiers = None
    if signifiers is not None:
        wanted_signifiers = {to_signifier(s) for s in _as_list(signifiers)}
    wanted_states = None
    if states is not None:
        wanted_states = {_to_state(s) for s in _as_list(states)}
    first = None if start is None else to_date(start)
    last = None if end is None else to_date(end)
    if first is not None and last is not None and first > last:
        raise InvalidDateError(
            f"Période invalide : {first.isoformat()} "
            f"est après {last.isoformat()}."
        )
    terms: list[str] = []
    if keyword is not None:
        terms = normalize_text(keyword).split()
        if not terms:
            raise InvalidSearchError("Le mot-clé ne peut pas être vide.")
    wanted_collection = None
    if collection is not None:
        wanted_collection = normalize_text(collection.strip())

    def matches(entry: Entry) -> bool:
        """Vrai si l'entrée respecte tous les critères fournis."""
        if wanted_kinds is not None and entry.kind not in wanted_kinds:
            return False
        if wanted_signifiers is not None and not (
            wanted_signifiers <= entry.signifiers
        ):
            return False
        if wanted_states is not None and not (
            isinstance(entry, Task) and entry.state in wanted_states
        ):
            return False
        if first is not None and entry.log_date < first:
            return False
        if last is not None and entry.log_date > last:
            return False
        if wanted_collection is not None and (
            entry.collection is None
            or normalize_text(entry.collection) != wanted_collection
        ):
            return False
        if terms:
            text = normalize_text(f"{entry.name} {entry.description}")
            return all(term in text for term in terms)
        return True

    found = [e for e in entries if matches(e)]
    # sorted() est stable : à date égale, l'ordre d'origine est gardé.
    return sorted(found, key=lambda e: e.log_date)
