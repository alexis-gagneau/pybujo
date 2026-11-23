"""Exceptions personnalisées de la bibliothèque bujo.

Toutes les erreurs "métier" héritent de :class:`BujoError`. Ça permet à
une application (CLI, web...) d'attraper d'un coup tout ce qui vient de
la bibliothèque avec un seul ``except BujoError``, sans masquer les vraies
erreurs de programmation (``AttributeError``, ``KeyError``...).

Pour certaines exceptions on hérite aussi d'une exception native proche
(``ValueError``, ``LookupError``, ``TypeError``) : un code qui ne connaît
pas bujo peut ainsi les traiter de façon générique.

Note : ce module n'importe volontairement rien du reste du package.
Les erreurs de transition reçoivent donc des chaînes et non des
``TaskState``, sinon ``entries`` et ``exceptions`` s'importeraient
mutuellement (import circulaire).
"""

from __future__ import annotations


class BujoError(Exception):
    """Classe mère de toutes les erreurs de la bibliothèque."""


class EmptyNameError(BujoError, ValueError):
    """Le nom d'une entrée est vide ou ne contient que des espaces."""

    def __init__(
        self, message: str = "Le nom d'une entrée ne peut pas être vide."
    ) -> None:
        """Crée l'erreur avec un message par défaut.

        :param message: message affiché à l'utilisateur.
        """
        super().__init__(message)


class InvalidDateError(BujoError, ValueError):
    """Une date ou une heure est invalide (format, type ou cohérence)."""


class EntryNotFoundError(BujoError, LookupError):
    """Aucune entrée du journal ne porte l'identifiant demandé."""

    def __init__(self, entry_id: str) -> None:
        """Mémorise l'identifiant introuvable.

        :param entry_id: l'identifiant qui a été cherché.
        """
        self.entry_id = entry_id
        super().__init__(f"Aucune entrée avec l'identifiant {entry_id!r}.")


class InvalidEntryTypeError(BujoError, TypeError):
    """L'opération demandée n'a pas de sens pour ce type d'entrée.

    Exemple : migrer une note ou terminer un événement.
    """

    def __init__(self, entry_id: str, expected: str, actual: str) -> None:
        """Décrit le type attendu et le type réellement trouvé.

        :param entry_id: identifiant de l'entrée concernée.
        :param expected: type attendu (ex. ``"task"``).
        :param actual: type réel de l'entrée (ex. ``"note"``).
        """
        self.entry_id = entry_id
        self.expected = expected
        self.actual = actual
        super().__init__(
            f"L'entrée {entry_id!r} est de type {actual!r} "
            f"mais l'opération demande le type {expected!r}."
        )


class InvalidStateTransitionError(BujoError):
    """Le passage d'un état de tâche à un autre est interdit."""

    def __init__(self, current: str, target: str) -> None:
        """Mémorise les deux états de la transition refusée.

        :param current: état actuel de la tâche.
        :param target: état demandé.
        """
        self.current = current
        self.target = target
        super().__init__(
            f"Transition interdite : {current!r} -> {target!r}."
        )


class InvalidSignifierError(BujoError, ValueError):
    """Le signifiant demandé n'existe pas (ni priorité, ni idée)."""

    def __init__(self, value: object) -> None:
        """Mémorise la valeur refusée.

        :param value: ce que l'appelant a fourni comme signifiant.
        """
        self.value = value
        super().__init__(
            f"Signifiant inconnu : {value!r} "
            "(attendu : '*' / priority ou '!' / idea)."
        )
