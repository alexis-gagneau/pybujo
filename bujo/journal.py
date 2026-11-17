"""Le journal : point d'entrée de la bibliothèque.

La classe :class:`Journal` regroupe les entrées et expose les actions
de l'utilisateur (ajouter, terminer, migrer, supprimer, lister).

Niveau 1 : le journal est une collection plate d'entrées. L'organisation
en Daily Logs et Monthly Logs viendra au niveau 2, par-dessus ce socle.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from datetime import date, time

from bujo.entries import Entry, Event, Note, Task
from bujo.exceptions import (
    EntryNotFoundError,
    InvalidDateError,
    InvalidEntryTypeError,
)
from bujo.signifiers import Signifier
from bujo.validators import to_date

logger = logging.getLogger(__name__)


class Journal:
    """Collection d'entrées et actions de haut niveau sur ces entrées."""

    def __init__(
        self, today_provider: Callable[[], date] = date.today
    ) -> None:
        """Crée un journal vide.

        :param today_provider: fonction qui renvoie la date du jour.
            Par défaut ``date.today``. On l'injecte pour pouvoir fixer
            la date dans les tests : sans ça, tout test dépendant de
            "aujourd'hui" casserait le lendemain.
        """
        # Dictionnaire {identifiant: entrée} :
        # - retrouver / supprimer une entrée par son id est en O(1) ;
        # - on garde l'ordre d'ajout (garanti depuis Python 3.7), donc
        #   l'affichage reste chronologique sans tri supplémentaire.
        # Une liste aurait imposé un parcours complet à chaque recherche.
        self._entries: dict[str, Entry] = {}
        self._today = today_provider

    def __len__(self) -> int:
        """Nombre total d'entrées dans le journal."""
        return len(self._entries)

    # ------------------------------------------------------------------
    # Ajout d'entrées
    # ------------------------------------------------------------------

    def add_task(
        self,
        name: str,
        description: str = "",
        log_date: date | str | None = None,
        signifiers: Iterable[Signifier | str] = (),
    ) -> Task:
        """Ajoute une tâche "à faire".

        :param name: nom de la tâche (non vide).
        :param description: description libre.
        :param log_date: jour du log ; aujourd'hui par défaut.
        :param signifiers: signifiants (priorité, idée) optionnels.
        :return: la tâche créée.
        :raises EmptyNameError: si le nom est vide.
        :raises InvalidDateError: si ``log_date`` est invalide.
        """
        task = Task(
            name,
            self._resolve_log_date(log_date),
            description,
            signifiers=signifiers,
        )
        self._store(task)
        return task

    def add_event(
        self,
        name: str,
        event_date: date | str,
        event_time: time | str | None = None,
        description: str = "",
        log_date: date | str | None = None,
        signifiers: Iterable[Signifier | str] = (),
    ) -> Event:
        """Ajoute un événement.

        :param name: nom de l'événement.
        :param event_date: jour où il a lieu.
        :param event_time: heure (optionnelle).
        :param description: description libre.
        :param log_date: jour du log ; aujourd'hui par défaut.
        :param signifiers: signifiants optionnels.
        :return: l'événement créé.
        :raises InvalidDateError: si une date ou l'heure est invalide.
        """
        event = Event(
            name,
            self._resolve_log_date(log_date),
            event_date,
            event_time,
            description,
            signifiers=signifiers,
        )
        self._store(event)
        return event

    def add_note(
        self,
        name: str,
        description: str = "",
        log_date: date | str | None = None,
        signifiers: Iterable[Signifier | str] = (),
    ) -> Note:
        """Ajoute une note.

        :param name: nom de la note.
        :param description: description libre.
        :param log_date: jour du log ; aujourd'hui par défaut.
        :param signifiers: signifiants optionnels.
        :return: la note créée.
        """
        note = Note(
            name,
            self._resolve_log_date(log_date),
            description,
            signifiers=signifiers,
        )
        self._store(note)
        return note

    # ------------------------------------------------------------------
    # Consultation
    # ------------------------------------------------------------------

    def get_entry(self, entry_id: str) -> Entry:
        """Retourne l'entrée correspondant à l'identifiant.

        :param entry_id: identifiant complet de l'entrée.
        :raises EntryNotFoundError: si l'identifiant est inconnu.
        """
        entry = self._entries.get(entry_id)
        if entry is None:
            logger.error("Entrée introuvable : %s", entry_id)
            raise EntryNotFoundError(entry_id)
        return entry

    def get_entries(self, log_date: date | str | None = None) -> list[Entry]:
        """Liste les entrées, éventuellement d'un seul jour.

        :param log_date: si fourni, ne garde que les entrées de ce log.
        :return: une nouvelle liste, dans l'ordre d'ajout.
        """
        entries = list(self._entries.values())
        if log_date is not None:
            day = to_date(log_date)
            entries = [e for e in entries if e.log_date == day]
        return entries

    def pending_tasks(self, log_date: date | str | None = None) -> list[Task]:
        """Liste les tâches en cours (état "à faire").

        :param log_date: si fourni, ne garde que les tâches de ce log.
        :return: une nouvelle liste, dans l'ordre d'ajout.
        """
        return [
            e
            for e in self.get_entries(log_date)
            if isinstance(e, Task) and e.is_pending
        ]

    # ------------------------------------------------------------------
    # Cycle de vie des tâches
    # ------------------------------------------------------------------

    def complete_task(self, entry_id: str) -> Task:
        """Marque une tâche comme terminée.

        :raises EntryNotFoundError: si l'identifiant est inconnu.
        :raises InvalidEntryTypeError: si l'entrée n'est pas une tâche.
        :raises InvalidStateTransitionError: si la tâche n'est plus
            "à faire".
        """
        task = self._get_task(entry_id)
        task.complete()
        logger.info("Tâche terminée : %s (%s)", task.name, task.id)
        return task

    def abandon_task(self, entry_id: str) -> Task:
        """Marque une tâche comme abandonnée.

        :raises EntryNotFoundError: si l'identifiant est inconnu.
        :raises InvalidEntryTypeError: si l'entrée n'est pas une tâche.
        :raises InvalidStateTransitionError: si la tâche n'est plus
            "à faire".
        """
        task = self._get_task(entry_id)
        task.abandon()
        logger.info("Tâche abandonnée : %s (%s)", task.name, task.id)
        return task

    def migrate_task(self, entry_id: str, target_date: date | str) -> Task:
        """Migre une tâche vers un autre jour.

        L'ancienne tâche passe à l'état "migrée" et une nouvelle tâche
        "à faire" est créée dans le log de ``target_date``.

        :param entry_id: identifiant de la tâche à migrer.
        :param target_date: jour de destination (postérieur au log
            de la tâche).
        :return: la **nouvelle** tâche créée à la destination.
        :raises InvalidDateError: si la destination n'est pas postérieure
            au log d'origine.
        """
        return self._carry_over(entry_id, target_date, Task.migrate)

    def schedule_task(self, entry_id: str, target_date: date | str) -> Task:
        """Planifie une tâche à une date future (Future Log).

        Même fonctionnement que :meth:`migrate_task`, mais l'ancienne
        tâche passe à l'état "planifiée".

        :return: la **nouvelle** tâche créée à la date prévue.
        """
        return self._carry_over(entry_id, target_date, Task.schedule)

    def delete_entry(self, entry_id: str) -> None:
        """Supprime définitivement une entrée (tâche, événement, note).

        :raises EntryNotFoundError: si l'identifiant est inconnu.
        """
        entry = self.get_entry(entry_id)
        del self._entries[entry_id]
        logger.info("Entrée supprimée : %s (%s)", entry.name, entry.id)

    # ------------------------------------------------------------------
    # Signifiants
    # ------------------------------------------------------------------

    def add_signifier(
        self, entry_id: str, signifier: Signifier | str
    ) -> Entry:
        """Ajoute un signifiant (priorité, idée) à une entrée.

        :raises EntryNotFoundError: si l'identifiant est inconnu.
        :raises InvalidSignifierError: si le signifiant est inconnu.
        """
        entry = self.get_entry(entry_id)
        entry.add_signifier(signifier)
        logger.info("Signifiant %s ajouté à %s", signifier, entry.id)
        return entry

    def remove_signifier(
        self, entry_id: str, signifier: Signifier | str
    ) -> Entry:
        """Retire un signifiant d'une entrée.

        :raises EntryNotFoundError: si l'identifiant est inconnu.
        :raises InvalidSignifierError: si le signifiant est inconnu.
        """
        entry = self.get_entry(entry_id)
        entry.remove_signifier(signifier)
        logger.info("Signifiant %s retiré de %s", signifier, entry.id)
        return entry

    # ------------------------------------------------------------------
    # Méthodes internes
    # ------------------------------------------------------------------

    def _resolve_log_date(self, log_date: date | str | None) -> date:
        """Retourne ``log_date`` converti, ou la date du jour si absent."""
        return self._today() if log_date is None else to_date(log_date)

    def _store(self, entry: Entry) -> None:
        """Range une entrée dans le journal et trace l'ajout."""
        self._entries[entry.id] = entry
        logger.info(
            "Ajout %s : %s (%s) au log du %s",
            entry.kind,
            entry.name,
            entry.id,
            entry.log_date.isoformat(),
        )

    def _get_task(self, entry_id: str) -> Task:
        """Retourne l'entrée si c'est bien une tâche, sinon lève."""
        entry = self.get_entry(entry_id)
        if not isinstance(entry, Task):
            logger.error(
                "Entrée %s de type %s utilisée comme une tâche",
                entry_id,
                entry.kind,
            )
            raise InvalidEntryTypeError(entry_id, "task", entry.kind)
        return entry

    def _carry_over(
        self,
        entry_id: str,
        target_date: date | str,
        transition: Callable[[Task], None],
    ) -> Task:
        """Logique commune à la migration et à la planification.

        L'ordre des opérations est important : on valide la date
        *avant* de changer l'état, et on change l'état *avant* de créer
        la nouvelle tâche. Comme ça, si quelque chose échoue (date
        invalide, tâche déjà terminée...), le journal reste exactement
        dans l'état où il était : pas de tâche à moitié migrée, pas de
        doublon créé pour rien.
        """
        task = self._get_task(entry_id)
        target = to_date(target_date)
        if target <= task.log_date:
            logger.error(
                "Destination %s non postérieure au log %s (tâche %s)",
                target.isoformat(),
                task.log_date.isoformat(),
                task.id,
            )
            raise InvalidDateError(
                f"La destination ({target.isoformat()}) doit être "
                f"postérieure au log d'origine "
                f"({task.log_date.isoformat()})."
            )
        transition(task)  # peut lever InvalidStateTransitionError
        # Le signifiant suit la tâche : une tâche prioritaire migrée
        # reste prioritaire.
        new_task = self.add_task(
            task.name, task.description, target, task.signifiers
        )
        logger.info(
            "Tâche %s reportée vers le %s (nouvelle tâche %s)",
            task.id,
            target.isoformat(),
            new_task.id,
        )
        return new_task
