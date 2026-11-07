"""Fonctions de validation et de conversion des saisies.

On les regroupe ici plutôt que dans ``entries.py`` parce qu'elles sont
aussi utilisées par ``journal.py`` (et le seront par la sauvegarde JSON
au niveau 3). Toute donnée venant de l'extérieur passe par ces fonctions
avant d'entrer dans le modèle : c'est notre première ligne de défense.
"""

from __future__ import annotations

from datetime import date, datetime, time

from bujo.exceptions import EmptyNameError, InvalidDateError


def clean_name(name: str) -> str:
    """Valide et nettoie le nom d'une entrée.

    :param name: nom saisi par l'utilisateur.
    :return: le nom sans espaces superflus au début et à la fin.
    :raises EmptyNameError: si le nom est vide ou n'est pas une chaîne.
    """
    # Un nom qui n'est pas une chaîne (None, 42...) est traité comme vide :
    # pour l'utilisateur le résultat est le même, "pas de nom valide".
    if not isinstance(name, str) or not name.strip():
        raise EmptyNameError()
    return name.strip()


def to_date(value: date | str) -> date:
    """Convertit une valeur en ``date``.

    Accepte une ``date`` ou une chaîne ISO ``AAAA-MM-JJ`` (pratique pour
    une CLI ou pour relire un fichier JSON).

    :param value: la date, ou sa représentation texte.
    :return: un objet ``date``.
    :raises InvalidDateError: si la valeur n'est pas convertible.
    """
    # ``datetime`` hérite de ``date`` : sans ce test, un datetime passerait
    # et on stockerait une heure par erreur dans un champ "jour".
    if isinstance(value, datetime):
        raise InvalidDateError(
            "Une date est attendue, pas un datetime : "
            f"{value!r}."
        )
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise InvalidDateError(
                f"Date invalide (format AAAA-MM-JJ attendu) : {value!r}."
            ) from exc
    raise InvalidDateError(
        f"Type de date non supporté : {type(value).__name__}."
    )


def to_time(value: time | str) -> time:
    """Convertit une valeur en ``time``.

    Accepte une ``time`` ou une chaîne ``HH:MM`` (ou ``HH:MM:SS``).

    :param value: l'heure, ou sa représentation texte.
    :return: un objet ``time``.
    :raises InvalidDateError: si la valeur n'est pas convertible.
    """
    if isinstance(value, time):
        return value
    if isinstance(value, str):
        try:
            return time.fromisoformat(value)
        except ValueError as exc:
            raise InvalidDateError(
                f"Heure invalide (format HH:MM attendu) : {value!r}."
            ) from exc
    raise InvalidDateError(
        f"Type d'heure non supporté : {type(value).__name__}."
    )
