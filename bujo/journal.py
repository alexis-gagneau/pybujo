"""Le journal : point d'entrée de la bibliothèque.

La classe :class:`Journal` regroupe les entrées et expose les actions
de l'utilisateur (ajouter, terminer, migrer, supprimer, lister), ainsi
que les vues par jour (:class:`DailyLog`) et par mois
(:class:`MonthlyLog`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from datetime import date, time

from bujo.collection import Collection
from bujo.entries import Entry, Event, Note, Task, TaskState
from bujo.exceptions import (
    CollectionNotFoundError,
    DuplicateCollectionError,
    DuplicateEntryError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidEntryTypeError,
)
from bujo.index import (
    CollectionIndex,
    DayIndex,
    JournalIndex,
    MonthIndex,
)
from bujo.logs import (
    DailyLog,
    FutureLog,
    MonthlyLog,
    month_start,
    next_month,
)
from bujo.search import search_entries
from bujo.signifiers import Signifier
from bujo.validators import clean_name, to_date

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
        # Index secondaire {jour: [identifiants]} ajouté au niveau 2.
        # Sans lui, afficher un Daily Log obligeait à parcourir tout le
        # journal ; avec lui on va directement aux entrées du jour. Le
        # prix à payer : il faut le tenir à jour dans _store() et dans
        # delete_entry(), et nulle part ailleurs.
        self._by_day: dict[date, list[str]] = {}
        # Collections, indexées par leur nom normalisé (casse ignorée) :
        # "Lecture" et "lecture" désignent la même page.
        self._collections: dict[str, Collection] = {}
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
        collection: str | None = None,
    ) -> Task:
        """Ajoute une tâche "à faire".

        :param name: nom de la tâche (non vide).
        :param description: description libre.
        :param log_date: jour du log ; aujourd'hui par défaut.
        :param signifiers: signifiants (priorité, idée) optionnels.
        :param collection: nom d'une collection existante (optionnel).
        :return: la tâche créée.
        :raises EmptyNameError: si le nom est vide.
        :raises InvalidDateError: si ``log_date`` est invalide.
        :raises InvalidSignifierError: si un signifiant est inconnu.
        """
        task = Task(
            name,
            self._resolve_log_date(log_date),
            description,
            signifiers=signifiers,
            collection=self._resolve_collection(collection),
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
        collection: str | None = None,
    ) -> Event:
        """Ajoute un événement.

        :param name: nom de l'événement.
        :param event_date: jour où il a lieu.
        :param event_time: heure (optionnelle).
        :param description: description libre.
        :param log_date: jour du log ; aujourd'hui par défaut.
        :param signifiers: signifiants optionnels.
        :param collection: nom d'une collection existante (optionnel).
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
            collection=self._resolve_collection(collection),
        )
        self._store(event)
        return event

    def add_note(
        self,
        name: str,
        description: str = "",
        log_date: date | str | None = None,
        signifiers: Iterable[Signifier | str] = (),
        collection: str | None = None,
    ) -> Note:
        """Ajoute une note.

        :param name: nom de la note.
        :param description: description libre.
        :param log_date: jour du log ; aujourd'hui par défaut.
        :param signifiers: signifiants optionnels.
        :param collection: nom d'une collection existante (optionnel).
        :return: la note créée.
        """
        note = Note(
            name,
            self._resolve_log_date(log_date),
            description,
            signifiers=signifiers,
            collection=self._resolve_collection(collection),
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
        if log_date is None:
            return list(self._entries.values())
        day = to_date(log_date)
        return [self._entries[i] for i in self._by_day.get(day, [])]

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

    def daily_log(self, day: date | str | None = None) -> DailyLog:
        """Retourne le Daily Log d'un jour (aujourd'hui par défaut).

        :param day: le jour voulu.
        :raises InvalidDateError: si le jour est invalide.
        """
        target = self._resolve_log_date(day)
        return DailyLog(target, self.get_entries(target))

    def monthly_log(
        self, year: int | None = None, month: int | None = None
    ) -> MonthlyLog:
        """Retourne le Monthly Log d'un mois (mois en cours par défaut).

        Il contient les entrées dont le log tombe dans le mois et, dans
        son calendrier, les événements qui *ont lieu* dans le mois, même
        s'ils ont été notés un autre mois.

        :param year: année (année courante si omise).
        :param month: mois de 1 à 12 (mois courant si omis).
        :raises InvalidDateError: si l'année ou le mois est invalide.
        """
        today = self._today()
        year = today.year if year is None else year
        month = today.month if month is None else month
        month_start(year, month)  # lève InvalidDateError si invalide

        days = sorted(
            d for d in self._by_day if (d.year, d.month) == (year, month)
        )
        entries = [e for d in days for e in self.get_entries(d)]
        # Le calendrier ne peut pas s'appuyer sur l'index par jour, qui
        # est basé sur la date du log et non sur celle de l'événement :
        # on parcourt donc tous les événements. C'est en O(n), acceptable
        # pour un journal personnel.
        calendar = [
            e
            for e in self._entries.values()
            if isinstance(e, Event)
            and (e.event_date.year, e.event_date.month) == (year, month)
        ]
        return MonthlyLog(year, month, entries, calendar)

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
        "à faire" est créée dans le log de ``target_date``, avec le même
        nom, la même description et les mêmes signifiants.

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

    def migrate_pending(
        self, from_day: date | str, to_day: date | str
    ) -> list[Task]:
        """Migre toutes les tâches en cours d'un jour vers un autre.

        C'est le geste de fin de journée du Bullet Journal : tout ce qui
        n'est pas fini est reporté.

        :param from_day: jour à "nettoyer".
        :param to_day: jour de destination (strictement postérieur).
        :return: les nouvelles tâches créées à la destination.
        :raises InvalidDateError: si une date est invalide ou si la
            destination n'est pas postérieure. Dans ce cas, rien n'est
            migré.
        """
        source = to_date(from_day)
        target = to_date(to_day)
        # On valide *avant* de migrer quoi que ce soit : une migration
        # en lot ne doit pas s'arrêter au milieu.
        self._ensure_forward(source, target)
        return self._migrate_all(self.pending_tasks(source), target)

    def migrate_month(self, year: int, month: int) -> list[Task]:
        """Migre les tâches en cours d'un mois vers le mois suivant.

        Les nouvelles tâches sont créées au 1er jour du mois suivant
        (le Monthly Log suivant n'a pas de jour précis, et le 1er est le
        choix le plus naturel). Décembre migre vers janvier de l'année
        suivante.

        :param year: année du mois à migrer.
        :param month: mois à migrer (1 à 12).
        :return: les nouvelles tâches créées.
        :raises InvalidDateError: si l'année ou le mois est invalide.
        """
        month_start(year, month)
        target = month_start(*next_month(year, month))
        pending = self.monthly_log(year, month).pending_tasks
        logger.info(
            "Migration du mois %04d-%02d : %d tâche(s) vers le %s",
            year,
            month,
            len(pending),
            target.isoformat(),
        )
        return self._migrate_all(pending, target)

    def delete_entry(self, entry_id: str) -> None:
        """Supprime définitivement une entrée (tâche, événement, note).

        :raises EntryNotFoundError: si l'identifiant est inconnu.
        """
        entry = self.get_entry(entry_id)
        del self._entries[entry_id]
        # Mise à jour de l'index par jour ; on supprime la clé quand le
        # jour devient vide pour que monthly_log() ne voie pas de jours
        # fantômes.
        ids = self._by_day[entry.log_date]
        ids.remove(entry_id)
        if not ids:
            del self._by_day[entry.log_date]
        logger.info("Entrée supprimée : %s (%s)", entry.name, entry.id)

    # ------------------------------------------------------------------
    # Future Log et planification
    # ------------------------------------------------------------------

    def plan_task(
        self,
        name: str,
        target_date: date | str,
        description: str = "",
        signifiers: Iterable[Signifier | str] = (),
        collection: str | None = None,
    ) -> Task:
        """Planifie directement une nouvelle tâche à une date future.

        Différence avec :meth:`schedule_task` : ici la tâche n'existe
        pas encore, on la note tout de suite dans le futur (Future Log).

        :param target_date: jour prévu, strictement après aujourd'hui.
        :raises InvalidDateError: si la date n'est pas dans le futur.
        """
        target = to_date(target_date)
        if target <= self._today():
            logger.error(
                "Planification refusée : %s n'est pas dans le futur",
                target.isoformat(),
            )
            raise InvalidDateError(
                f"La date planifiée ({target.isoformat()}) doit être "
                "postérieure à aujourd'hui."
            )
        return self.add_task(
            name, description, target, signifiers, collection=collection
        )

    def future_log(self, months: int = 6) -> FutureLog:
        """Retourne le Future Log : les mois à venir.

        Il commence au mois *suivant* le mois courant (le mois courant
        est couvert par le Monthly Log).

        :param months: nombre de mois à couvrir (6 par défaut, comme
            sur la page papier).
        :raises InvalidDateError: si ``months`` n'est pas un entier
            positif, ou si on dépasse l'année 9999.
        """
        if not isinstance(months, int) or isinstance(months, bool) or (
            months < 1
        ):
            raise InvalidDateError(
                f"Nombre de mois invalide : {months!r} (entier >= 1)."
            )
        today = self._today()
        year, month = next_month(today.year, today.month)
        logs = []
        for position in range(months):
            if position:
                year, month = next_month(year, month)
            logs.append(self.monthly_log(year, month))
        return FutureLog(logs)

    # ------------------------------------------------------------------
    # Collections et index
    # ------------------------------------------------------------------

    def create_collection(
        self, name: str, description: str = ""
    ) -> Collection:
        """Crée une collection.

        :raises EmptyNameError: si le nom est vide.
        :raises DuplicateCollectionError: si elle existe déjà (la casse
            est ignorée).
        """
        collection = Collection(name, description)
        if collection.key in self._collections:
            logger.error("Collection déjà existante : %s", collection.name)
            raise DuplicateCollectionError(collection.name)
        self._collections[collection.key] = collection
        logger.info("Collection créée : %s", collection.name)
        return collection

    def add_collection(self, collection: Collection) -> None:
        """Ajoute une collection déjà construite (rechargement).

        :raises DuplicateCollectionError: si elle existe déjà.
        """
        if collection.key in self._collections:
            logger.error("Collection déjà existante : %s", collection.name)
            raise DuplicateCollectionError(collection.name)
        self._collections[collection.key] = collection

    def get_collection(self, name: str) -> Collection:
        """Retourne une collection par son nom (casse ignorée).

        :raises CollectionNotFoundError: si elle n'existe pas.
        """
        found = self._collections.get(clean_name(name).casefold())
        if found is None:
            logger.error("Collection introuvable : %s", name)
            raise CollectionNotFoundError(name)
        return found

    def collections(self) -> list[Collection]:
        """Liste les collections, dans l'ordre de création."""
        return list(self._collections.values())

    def collection_entries(self, name: str) -> list[Entry]:
        """Liste les entrées d'une collection, dans l'ordre d'ajout.

        :raises CollectionNotFoundError: si elle n'existe pas.
        """
        collection = self.get_collection(name)
        return [
            e
            for e in self._entries.values()
            if e.collection == collection.name
        ]

    def add_to_collection(self, entry_id: str, name: str) -> Entry:
        """Rattache une entrée existante à une collection.

        Si l'entrée était déjà dans une autre collection, elle la quitte.

        :raises EntryNotFoundError: si l'entrée est inconnue.
        :raises CollectionNotFoundError: si la collection est inconnue.
        """
        entry = self.get_entry(entry_id)
        entry.collection = self.get_collection(name).name
        logger.info("Entrée %s rattachée à %s", entry.id, entry.collection)
        return entry

    def remove_from_collection(self, entry_id: str) -> Entry:
        """Détache une entrée de sa collection (sans effet si aucune).

        :raises EntryNotFoundError: si l'entrée est inconnue.
        """
        entry = self.get_entry(entry_id)
        entry.collection = None
        logger.info("Entrée %s détachée de sa collection", entry.id)
        return entry

    def delete_collection(self, name: str) -> int:
        """Supprime une collection **sans supprimer ses entrées**.

        Les entrées sont simplement détachées : supprimer une page
        thématique ne doit pas faire disparaître des tâches ou des notes
        qui existent aussi dans leur log quotidien.

        :return: le nombre d'entrées détachées.
        :raises CollectionNotFoundError: si elle n'existe pas.
        """
        collection = self.get_collection(name)
        members = self.collection_entries(collection.name)
        for entry in members:
            entry.collection = None
        del self._collections[collection.key]
        logger.info(
            "Collection supprimée : %s (%d entrée(s) détachée(s))",
            collection.name,
            len(members),
        )
        return len(members)

    def index(self) -> JournalIndex:
        """Construit l'Index : logs par mois et par jour, collections."""
        months: dict[tuple[int, int], list[DayIndex]] = {}
        for day in sorted(self._by_day):
            months.setdefault((day.year, day.month), []).append(
                DayIndex(day, len(self._by_day[day]))
            )
        month_items = tuple(
            MonthIndex(year, month, tuple(days))
            for (year, month), days in months.items()
        )
        counts: dict[str, int] = {}
        for entry in self._entries.values():
            if entry.collection is not None:
                key = entry.collection.casefold()
                counts[key] = counts.get(key, 0) + 1
        collection_items = tuple(
            CollectionIndex(c.name, c.description, counts.get(c.key, 0))
            for c in sorted(self._collections.values(), key=lambda c: c.key)
        )
        return JournalIndex(month_items, collection_items)

    # ------------------------------------------------------------------
    # Recherche et restauration
    # ------------------------------------------------------------------

    def search(
        self,
        *,
        kinds: Iterable[str] | str | None = None,
        signifiers: Iterable[Signifier | str] | Signifier | str | None = None,
        states: Iterable[TaskState | str] | TaskState | str | None = None,
        start: date | str | None = None,
        end: date | str | None = None,
        keyword: str | None = None,
        collection: str | None = None,
    ) -> list[Entry]:
        """Recherche des entrées par critères combinés (ET).

        Voir :func:`bujo.search.search_entries` pour le détail des
        critères. Sans aucun critère, retourne toutes les entrées
        classées par date de log.
        """
        results = search_entries(
            self._entries.values(),
            kinds=kinds,
            signifiers=signifiers,
            states=states,
            start=start,
            end=end,
            keyword=keyword,
            collection=collection,
        )
        logger.debug("Recherche : %d résultat(s)", len(results))
        return results

    def add_entry(self, entry: Entry) -> None:
        """Ajoute une entrée déjà construite (rechargement d'une sauvegarde).

        Pour une saisie normale, préférer ``add_task``, ``add_event`` et
        ``add_note``, qui génèrent l'identifiant.

        :raises DuplicateEntryError: si l'identifiant existe déjà.
        :raises CollectionNotFoundError: si la collection de l'entrée
            n'existe pas dans le journal.
        """
        if entry.id in self._entries:
            logger.error("Identifiant déjà utilisé : %s", entry.id)
            raise DuplicateEntryError(entry.id)
        if entry.collection is not None:
            # On aligne la casse sur la collection réellement connue.
            entry.collection = self.get_collection(entry.collection).name
        self._store(entry)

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

    def _resolve_collection(self, name: str | None) -> str | None:
        """Vérifie qu'une collection existe et retourne son vrai nom."""
        if name is None:
            return None
        return self.get_collection(name).name

    def _store(self, entry: Entry) -> None:
        """Range une entrée dans le journal, l'indexe et trace l'ajout."""
        self._entries[entry.id] = entry
        self._by_day.setdefault(entry.log_date, []).append(entry.id)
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

    @staticmethod
    def _ensure_forward(origin: date, target: date) -> None:
        """Vérifie que ``target`` est strictement après ``origin``."""
        if target <= origin:
            logger.error(
                "Destination %s non postérieure au log %s",
                target.isoformat(),
                origin.isoformat(),
            )
            raise InvalidDateError(
                f"La destination ({target.isoformat()}) doit être "
                f"postérieure au log d'origine ({origin.isoformat()})."
            )

    def _migrate_all(self, tasks: list[Task], target: date) -> list[Task]:
        """Migre une liste de tâches vers ``target``."""
        # ``tasks`` est déjà une liste figée : les nouvelles tâches
        # créées pendant la boucle ne sont donc pas re-migrées.
        return [self.migrate_task(t.id, target) for t in tasks]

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
        self._ensure_forward(task.log_date, target)
        transition(task)  # peut lever InvalidStateTransitionError
        # La priorité (ou l'idée) suit la tâche : une tâche prioritaire
        # migrée reste prioritaire.
        new_task = self.add_task(
            task.name,
            task.description,
            target,
            task.signifiers,
            collection=task.collection,
        )
        logger.info(
            "Tâche %s reportée vers le %s (nouvelle tâche %s)",
            task.id,
            target.isoformat(),
            new_task.id,
        )
        return new_task
