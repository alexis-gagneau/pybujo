"""Les signifiants du Bullet Journal : priorité et idée.

Un signifiant se place *devant* le symbole d'une entrée pour lui donner
un sens de plus (``* • Rendre le rapport`` = tâche prioritaire). Il est
indépendant du type d'entrée : on peut marquer une tâche, un événement
ou une note, et une même entrée peut en porter plusieurs.
"""

from __future__ import annotations

from enum import Enum

from bujo.exceptions import InvalidSignifierError


class Signifier(Enum):
    """Signifiants disponibles (la valeur est le symbole affiché)."""

    PRIORITY = "*"
    IDEA = "!"

    @property
    def symbol(self) -> str:
        """Symbole du signifiant dans le rapid logging."""
        return self.value


# Table de correspondance texte -> signifiant. Elle permet à une CLI ou à
# un fichier JSON de donner "*", "priority" ou "priorité" indifféremment,
# sans que l'appelant ait à importer l'énumération.
_LOOKUP: dict[str, Signifier] = {
    "*": Signifier.PRIORITY,
    "priority": Signifier.PRIORITY,
    "priorite": Signifier.PRIORITY,
    "priorité": Signifier.PRIORITY,
    "!": Signifier.IDEA,
    "idea": Signifier.IDEA,
    "idee": Signifier.IDEA,
    "idée": Signifier.IDEA,
}


def to_signifier(value: Signifier | str) -> Signifier:
    """Convertit une valeur en :class:`Signifier`.

    :param value: un signifiant, son symbole (``"*"``) ou son nom
        (``"priority"``, ``"idée"``...).
    :return: le signifiant correspondant.
    :raises InvalidSignifierError: si la valeur n'est pas reconnue.
    """
    if isinstance(value, Signifier):
        return value
    if isinstance(value, str):
        found = _LOOKUP.get(value.strip().lower())
        if found is not None:
            return found
    raise InvalidSignifierError(value)
