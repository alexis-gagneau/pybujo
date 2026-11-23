"""Modèle objet des entrées du journal : tâches, événements et notes.

Le Bullet Journal distingue trois types d'entrées qui ont une base
commune (un nom, une description, une date de log...) mais pas le même
comportement. On modélise donc une classe abstraite :class:`Entry` et
trois classes filles : :class:`Task`, :class:`Event` et :class:`Note`.

Seule la tâche a un cycle de vie (à faire, terminée, migrée...). On l'a
volontairement mis dans ``Task`` et pas dans ``Entry`` : un événement ou
une note ne se "termine" pas, et mettre ``complete()`` dans la classe
mère aurait obligé les autres classes à lever une erreur pour une
méthode qu'elles ne devraient même pas avoir.
"""

from __future__ import annotations

import logging
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import date, datetime, time
from enum import Enum

from bujo.exceptions import InvalidStateTransitionError
from bujo.signifiers import Signifier, to_signifier
from bujo.validators import clean_name, to_date, to_time

logger = logging.getLogger(__name__)


class TaskState(Enum):
    """États possibles d'une tâche."""

    TODO = "todo"
    DONE = "done"
    MIGRATED = "migrated"
    SCHEDULED = "scheduled"
    ABANDONED = "abandoned"


# Table des transitions autorisées. On a préféré un dictionnaire à une
# cascade de if/elif : les règles sont lisibles d'un coup d'œil, et pour
# en changer une il suffit de modifier cette table (pas la logique).
#
# Règle retenue : seule une tâche "à faire" peut changer d'état, et les
# quatre autres états sont définitifs. Ça colle à la méthode : une tâche
# migrée ou planifiée est "recopiée" ailleurs en tant que nouvelle tâche,
# donc l'ancienne ne doit plus bouger. Et l'énoncé demande explicitement
# d'interdire de terminer une tâche abandonnée.
_ALLOWED_TRANSITIONS: dict[TaskState, frozenset[TaskState]] = {
    TaskState.TODO: frozenset(
        {
            TaskState.DONE,
            TaskState.MIGRATED,
            TaskState.SCHEDULED,
            TaskState.ABANDONED,
        }
    ),
    TaskState.DONE: frozenset(),
    TaskState.MIGRATED: frozenset(),
    TaskState.SCHEDULED: frozenset(),
    TaskState.ABANDONED: frozenset(),
}

# Symboles du rapid logging. L'abandon est normalement représenté par une
# tâche barrée, ce qui n'est pas faisable en texte brut : on utilise "~".
_TASK_SYMBOLS: dict[TaskState, str] = {
    TaskState.TODO: "•",
    TaskState.DONE: "×",
    TaskState.MIGRATED: ">",
    TaskState.SCHEDULED: "<",
    TaskState.ABANDONED: "~",
}


class Entry(ABC):
    """Entrée générique du journal (classe abstraite).

    Une entrée est identifiée par un UUID, pas par son nom : deux tâches
    peuvent porter le même nom, et une tâche migrée réapparaît chaque
    jour sous le même nom.

    Les attributs sont "privés" (préfixe ``_``) et exposés via des
    propriétés. Ce qui ne doit jamais changer (identifiant, date de
    création, date du log) n'a pas de setter.
    """

    def __init__(
        self,
        name: str,
        log_date: date | str,
        description: str = "",
        *,
        entry_id: str | None = None,
        created_at: datetime | None = None,
        signifiers: Iterable[Signifier | str] = (),
        collection: str | None = None,
    ) -> None:
        """Initialise une entrée.

        :param name: nom de l'entrée (non vide).
        :param log_date: date du log auquel l'entrée appartient.
        :param description: description libre (optionnelle).
        :param entry_id: identifiant imposé. Réservé au rechargement
            d'une entrée sauvegardée ; sinon un UUID est généré.
        :param created_at: date de création imposée (même usage).
        :param signifiers: signifiants de départ (priorité, idée).
        :param collection: nom de la collection de rattachement. C'est
            le :class:`Journal` qui vérifie que la collection existe.
        :raises EmptyNameError: si le nom est vide.
        :raises InvalidDateError: si la date du log est invalide.
        :raises InvalidSignifierError: si un signifiant est inconnu.
        """
        self._id: str = entry_id or str(uuid.uuid4())
        self._name: str = clean_name(name)
        self._description: str = (description or "").strip()
        self._log_date: date = to_date(log_date)
        self._created_at: datetime = created_at or datetime.now()
        self._signifiers: set[Signifier] = {
            to_signifier(sig) for sig in signifiers
        }
        self._collection: str | None = (
            None if collection is None else clean_name(collection)
        )

    @property
    def id(self) -> str:
        """Identifiant unique de l'entrée (lecture seule)."""
        return self._id

    @property
    def name(self) -> str:
        """Nom de l'entrée."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        """Renomme l'entrée (le nouveau nom doit être non vide)."""
        # Le setter repasse par la même validation que le constructeur :
        # impossible de se retrouver avec un nom vide en renommant.
        self._name = clean_name(value)

    @property
    def description(self) -> str:
        """Description de l'entrée."""
        return self._description

    @description.setter
    def description(self, value: str) -> None:
        """Modifie la description de l'entrée."""
        self._description = (value or "").strip()

    @property
    def log_date(self) -> date:
        """Date du log auquel l'entrée appartient (lecture seule)."""
        return self._log_date

    @property
    def created_at(self) -> datetime:
        """Date et heure de création (lecture seule)."""
        return self._created_at

    @property
    def collection(self) -> str | None:
        """Nom de la collection de rattachement (``None`` si aucune)."""
        return self._collection

    @collection.setter
    def collection(self, value: str | None) -> None:
        """Rattache l'entrée à une collection (ou la détache avec None).

        À utiliser via ``Journal.add_to_collection`` : seul le journal
        sait si la collection existe vraiment.
        """
        self._collection = None if value is None else clean_name(value)

    @property
    def signifiers(self) -> frozenset[Signifier]:
        """Signifiants de l'entrée (copie non modifiable)."""
        # frozenset : l'appelant ne peut pas modifier notre ensemble
        # interne sans passer par add_signifier / remove_signifier.
        return frozenset(self._signifiers)

    def add_signifier(self, signifier: Signifier | str) -> None:
        """Ajoute un signifiant (sans effet s'il est déjà présent).

        :raises InvalidSignifierError: si le signifiant est inconnu.
        """
        self._signifiers.add(to_signifier(signifier))

    def remove_signifier(self, signifier: Signifier | str) -> None:
        """Retire un signifiant (sans effet s'il est absent).

        :raises InvalidSignifierError: si le signifiant est inconnu.
        """
        self._signifiers.discard(to_signifier(signifier))

    @property
    @abstractmethod
    def kind(self) -> str:
        """Type de l'entrée sous forme de texte (``"task"``...)."""

    @property
    @abstractmethod
    def symbol(self) -> str:
        """Symbole du rapid logging associé à l'entrée."""

    def __eq__(self, other: object) -> bool:
        """Deux entrées sont égales si elles ont le même identifiant."""
        if not isinstance(other, Entry):
            return NotImplemented
        return self._id == other._id

    def __hash__(self) -> int:
        """Hash cohérent avec ``__eq__`` (basé sur l'identifiant)."""
        return hash(self._id)

    def __repr__(self) -> str:
        """Représentation lisible pour le débogage."""
        return (
            f"{type(self).__name__}(id={self._id!r}, "
            f"name={self._name!r}, log_date={self._log_date.isoformat()})"
        )


class Task(Entry):
    """Tâche avec un cycle de vie (voir :class:`TaskState`)."""

    def __init__(
        self,
        name: str,
        log_date: date | str,
        description: str = "",
        *,
        state: TaskState = TaskState.TODO,
        entry_id: str | None = None,
        created_at: datetime | None = None,
        signifiers: Iterable[Signifier | str] = (),
        collection: str | None = None,
    ) -> None:
        """Initialise une tâche, "à faire" par défaut.

        :param state: état initial (autre que TODO seulement pour
            recharger une tâche sauvegardée).
        """
        super().__init__(
            name,
            log_date,
            description,
            entry_id=entry_id,
            created_at=created_at,
            signifiers=signifiers,
            collection=collection,
        )
        self._state: TaskState = state

    @property
    def kind(self) -> str:
        """Retourne ``"task"``."""
        return "task"

    @property
    def state(self) -> TaskState:
        """État courant de la tâche (modifié via les méthodes d'action)."""
        return self._state

    @property
    def is_pending(self) -> bool:
        """Vrai si la tâche est encore "à faire"."""
        return self._state is TaskState.TODO

    @property
    def symbol(self) -> str:
        """Symbole de la tâche, qui dépend de son état."""
        return _TASK_SYMBOLS[self._state]

    def complete(self) -> None:
        """Marque la tâche comme terminée.

        :raises InvalidStateTransitionError: si la tâche n'est plus
            "à faire" (déjà terminée, abandonnée...).
        """
        self._change_state(TaskState.DONE)

    def migrate(self) -> None:
        """Marque la tâche comme migrée (reportée à un autre jour).

        :raises InvalidStateTransitionError: si la tâche n'est plus
            "à faire".
        """
        self._change_state(TaskState.MIGRATED)

    def schedule(self) -> None:
        """Marque la tâche comme planifiée (Future Log).

        :raises InvalidStateTransitionError: si la tâche n'est plus
            "à faire".
        """
        self._change_state(TaskState.SCHEDULED)

    def abandon(self) -> None:
        """Marque la tâche comme abandonnée.

        :raises InvalidStateTransitionError: si la tâche n'est plus
            "à faire".
        """
        self._change_state(TaskState.ABANDONED)

    def _change_state(self, target: TaskState) -> None:
        """Applique une transition si elle est autorisée.

        Toutes les méthodes publiques passent par ici : la règle n'est
        écrite qu'à un seul endroit.
        """
        if target not in _ALLOWED_TRANSITIONS[self._state]:
            # On loggue en ERROR avant de lever : c'est une action
            # utilisateur refusée, on veut en garder une trace dans
            # le fichier d'erreurs.
            logger.error(
                "Transition refusée pour la tâche %s : %s -> %s",
                self._id,
                self._state.value,
                target.value,
            )
            raise InvalidStateTransitionError(
                self._state.value, target.value
            )
        logger.debug(
            "Tâche %s : %s -> %s",
            self._id,
            self._state.value,
            target.value,
        )
        self._state = target


class Event(Entry):
    """Événement : une date et, éventuellement, une heure."""

    def __init__(
        self,
        name: str,
        log_date: date | str,
        event_date: date | str,
        event_time: time | str | None = None,
        description: str = "",
        *,
        entry_id: str | None = None,
        created_at: datetime | None = None,
        signifiers: Iterable[Signifier | str] = (),
        collection: str | None = None,
    ) -> None:
        """Initialise un événement.

        :param event_date: jour où l'événement a lieu.
        :param event_time: heure de l'événement (optionnelle).
        :raises InvalidDateError: si la date ou l'heure est invalide.
        """
        super().__init__(
            name,
            log_date,
            description,
            entry_id=entry_id,
            created_at=created_at,
            signifiers=signifiers,
            collection=collection,
        )
        # Attention : ``log_date`` (quand on a écrit l'événement) et
        # ``event_date`` (quand il a lieu) sont deux choses différentes.
        # On note souvent un rendez-vous plusieurs jours à l'avance.
        self._event_date: date = to_date(event_date)
        self._event_time: time | None = (
            None if event_time is None else to_time(event_time)
        )

    @property
    def kind(self) -> str:
        """Retourne ``"event"``."""
        return "event"

    @property
    def symbol(self) -> str:
        """Retourne le symbole des événements."""
        return "○"

    @property
    def event_date(self) -> date:
        """Jour où l'événement a lieu."""
        return self._event_date

    @property
    def event_time(self) -> time | None:
        """Heure de l'événement, ou ``None`` s'il dure toute la journée."""
        return self._event_time


class Note(Entry):
    """Note : une information à retenir, sans action associée."""

    @property
    def kind(self) -> str:
        """Retourne ``"note"``."""
        return "note"

    @property
    def symbol(self) -> str:
        """Retourne le symbole des notes."""
        return "–"
