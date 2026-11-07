"""Tests du journal : ajout, consultation, cycle de vie, suppression."""

from datetime import date, time

import pytest

from bujo import Journal
from bujo.entries import Event, Note, Task, TaskState
from bujo.exceptions import (
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidEntryTypeError,
    InvalidStateTransitionError,
)


class TestAdding:
    """Ajout d'entrées."""

    def test_add_task_defaults_to_today(
        self, journal: Journal, today: date
    ) -> None:
        """Sans date, la tâche va dans le log du jour."""
        task = journal.add_task("courses", "pain, lait")
        assert isinstance(task, Task)
        assert task.log_date == today
        assert task.description == "pain, lait"
        assert task.state is TaskState.TODO
        assert len(journal) == 1

    def test_add_task_on_other_day(self, journal: Journal) -> None:
        """On peut viser un autre jour (objet date ou texte)."""
        assert journal.add_task("a", log_date="2026-12-01").log_date == (
            date(2026, 12, 1)
        )
        assert journal.add_task("b", log_date=date(2026, 12, 2)).log_date == (
            date(2026, 12, 2)
        )

    def test_add_task_empty_name(self, journal: Journal) -> None:
        """Un nom vide est refusé et rien n'est ajouté."""
        with pytest.raises(EmptyNameError):
            journal.add_task("  ")
        assert len(journal) == 0

    def test_add_task_invalid_date(self, journal: Journal) -> None:
        """Une date de log invalide est refusée."""
        with pytest.raises(InvalidDateError):
            journal.add_task("a", log_date="demain")
        assert len(journal) == 0

    def test_same_name_twice(self, journal: Journal) -> None:
        """Deux tâches de même nom coexistent (ids différents)."""
        a = journal.add_task("courses")
        b = journal.add_task("courses")
        assert a.id != b.id
        assert len(journal) == 2

    def test_add_event(self, journal: Journal, today: date) -> None:
        """Ajout d'un événement avec date et heure."""
        event = journal.add_event("dentiste", "2026-11-10", "14:30")
        assert isinstance(event, Event)
        assert event.event_date == date(2026, 11, 10)
        assert event.event_time == time(14, 30)
        assert event.log_date == today

    def test_add_event_without_time(self, journal: Journal) -> None:
        """L'heure d'un événement est optionnelle."""
        assert journal.add_event("fête", "2026-12-24").event_time is None

    def test_add_event_invalid_date(self, journal: Journal) -> None:
        """Une date d'événement invalide est refusée."""
        with pytest.raises(InvalidDateError):
            journal.add_event("a", "n'importe quoi")
        assert len(journal) == 0

    def test_add_note(self, journal: Journal) -> None:
        """Ajout d'une note."""
        note = journal.add_note("idée", "un projet")
        assert isinstance(note, Note)
        assert len(journal) == 1


class TestQuerying:
    """Consultation du journal."""

    def test_get_entry(self, journal: Journal) -> None:
        """On retrouve une entrée par son identifiant."""
        task = journal.add_task("a")
        assert journal.get_entry(task.id) is task

    def test_get_unknown_entry(self, journal: Journal) -> None:
        """Un identifiant inconnu lève EntryNotFoundError."""
        with pytest.raises(EntryNotFoundError) as info:
            journal.get_entry("inconnu")
        assert info.value.entry_id == "inconnu"

    def test_get_entries_keeps_insertion_order(
        self, journal: Journal
    ) -> None:
        """Les entrées sortent dans l'ordre d'ajout."""
        names = ["c", "a", "b"]
        for name in names:
            journal.add_task(name)
        assert [e.name for e in journal.get_entries()] == names

    def test_get_entries_returns_copy(self, journal: Journal) -> None:
        """Modifier la liste renvoyée ne touche pas au journal."""
        journal.add_task("a")
        journal.get_entries().clear()
        assert len(journal) == 1

    def test_get_entries_filtered_by_day(self, journal: Journal) -> None:
        """Le filtre par date ne garde que le log demandé."""
        journal.add_task("today")
        other = journal.add_task("later", log_date="2026-11-05")
        assert journal.get_entries("2026-11-05") == [other]

    def test_pending_tasks_only_todo_tasks(self, journal: Journal) -> None:
        """Seules les tâches à faire sont "en cours"."""
        todo = journal.add_task("todo")
        done = journal.add_task("done")
        journal.add_task("abandoned")
        journal.add_event("event", "2026-11-10")
        journal.add_note("note")
        journal.complete_task(done.id)
        journal.abandon_task(journal.get_entries()[2].id)
        assert journal.pending_tasks() == [todo]

    def test_pending_tasks_filtered_by_day(self, journal: Journal) -> None:
        """pending_tasks accepte aussi un filtre par jour."""
        journal.add_task("today")
        other = journal.add_task("later", log_date="2026-11-05")
        assert journal.pending_tasks("2026-11-05") == [other]

    def test_pending_tasks_empty(self, journal: Journal) -> None:
        """Un journal vide n'a aucune tâche en cours."""
        assert journal.pending_tasks() == []


class TestLifecycle:
    """Cycle de vie des tâches via le journal."""

    def test_complete(self, journal: Journal) -> None:
        """Terminer une tâche la sort des tâches en cours."""
        task = journal.add_task("a")
        assert journal.complete_task(task.id).state is TaskState.DONE
        assert journal.pending_tasks() == []

    def test_abandon(self, journal: Journal) -> None:
        """Abandonner une tâche la sort des tâches en cours."""
        task = journal.add_task("a")
        assert journal.abandon_task(task.id).state is TaskState.ABANDONED
        assert journal.pending_tasks() == []

    def test_complete_twice(self, journal: Journal) -> None:
        """Terminer deux fois la même tâche est une erreur."""
        task = journal.add_task("a")
        journal.complete_task(task.id)
        with pytest.raises(InvalidStateTransitionError):
            journal.complete_task(task.id)

    def test_complete_abandoned(self, journal: Journal) -> None:
        """Terminer une tâche abandonnée est interdit."""
        task = journal.add_task("a")
        journal.abandon_task(task.id)
        with pytest.raises(InvalidStateTransitionError):
            journal.complete_task(task.id)

    def test_complete_unknown(self, journal: Journal) -> None:
        """Terminer une tâche inconnue lève EntryNotFoundError."""
        with pytest.raises(EntryNotFoundError):
            journal.complete_task("inconnu")

    @pytest.mark.parametrize(
        "method",
        ["complete_task", "abandon_task"],
    )
    def test_action_on_note_or_event(
        self, journal: Journal, method: str
    ) -> None:
        """Terminer / abandonner une note ou un événement est refusé."""
        note = journal.add_note("n")
        event = journal.add_event("e", "2026-11-10")
        for entry in (note, event):
            with pytest.raises(InvalidEntryTypeError) as info:
                getattr(journal, method)(entry.id)
            assert info.value.actual == entry.kind


class TestMigrationAndScheduling:
    """Migration et planification."""

    def test_migrate_creates_new_task(self, journal: Journal) -> None:
        """La tâche d'origine est migrée, une copie "à faire" apparaît."""
        old = journal.add_task("rapport", "finir la partie 2")
        new = journal.migrate_task(old.id, "2026-11-03")
        assert old.state is TaskState.MIGRATED
        assert new.state is TaskState.TODO
        assert new.id != old.id
        assert new.name == old.name
        assert new.description == old.description
        assert new.log_date == date(2026, 11, 3)
        assert len(journal) == 2

    def test_migrate_twice_in_chain(self, journal: Journal) -> None:
        """Une tâche peut être migrée de jour en jour."""
        first = journal.add_task("rapport")
        second = journal.migrate_task(first.id, "2026-11-03")
        third = journal.migrate_task(second.id, date(2026, 11, 4))
        assert third.log_date == date(2026, 11, 4)
        assert journal.pending_tasks() == [third]

    def test_schedule(self, journal: Journal) -> None:
        """Planifier marque "planifiée" et crée la tâche future."""
        old = journal.add_task("vacances")
        new = journal.schedule_task(old.id, "2027-01-15")
        assert old.state is TaskState.SCHEDULED
        assert new.log_date == date(2027, 1, 15)

    @pytest.mark.parametrize("target", ["2026-11-02", "2026-11-01"])
    def test_target_must_be_after_origin(
        self, journal: Journal, target: str
    ) -> None:
        """La destination doit être strictement postérieure."""
        task = journal.add_task("a")
        with pytest.raises(InvalidDateError):
            journal.migrate_task(task.id, target)
        # Rien n'a changé : pas d'état modifié, pas de copie.
        assert task.state is TaskState.TODO
        assert len(journal) == 1

    def test_invalid_target_date(self, journal: Journal) -> None:
        """Une destination mal formée est refusée sans effet de bord."""
        task = journal.add_task("a")
        with pytest.raises(InvalidDateError):
            journal.schedule_task(task.id, "bientôt")
        assert task.state is TaskState.TODO
        assert len(journal) == 1

    def test_migrate_done_task_is_atomic(self, journal: Journal) -> None:
        """Migrer une tâche terminée échoue sans créer de copie."""
        task = journal.add_task("a")
        journal.complete_task(task.id)
        with pytest.raises(InvalidStateTransitionError):
            journal.migrate_task(task.id, "2026-11-03")
        assert task.state is TaskState.DONE
        assert len(journal) == 1

    def test_migrate_note_forbidden(self, journal: Journal) -> None:
        """Cas cité par le sujet : migrer une note."""
        note = journal.add_note("n")
        with pytest.raises(InvalidEntryTypeError):
            journal.migrate_task(note.id, "2026-11-03")

    def test_migrate_unknown(self, journal: Journal) -> None:
        """Migrer une entrée inconnue lève EntryNotFoundError."""
        with pytest.raises(EntryNotFoundError):
            journal.migrate_task("inconnu", "2026-11-03")


class TestDeletion:
    """Suppression d'entrées."""

    def test_delete_task(self, journal: Journal) -> None:
        """Une tâche supprimée disparaît du journal."""
        task = journal.add_task("a")
        journal.delete_entry(task.id)
        assert len(journal) == 0
        with pytest.raises(EntryNotFoundError):
            journal.get_entry(task.id)

    def test_delete_only_target(self, journal: Journal) -> None:
        """Supprimer une tâche ne touche pas sa jumelle de même nom."""
        a = journal.add_task("courses")
        b = journal.add_task("courses")
        journal.delete_entry(a.id)
        assert journal.get_entries() == [b]

    def test_delete_any_entry_type(self, journal: Journal) -> None:
        """Les notes et événements se suppriment aussi."""
        note = journal.add_note("n")
        event = journal.add_event("e", "2026-11-10")
        journal.delete_entry(note.id)
        journal.delete_entry(event.id)
        assert len(journal) == 0

    def test_delete_unknown(self, journal: Journal) -> None:
        """Supprimer un identifiant inconnu lève EntryNotFoundError."""
        with pytest.raises(EntryNotFoundError):
            journal.delete_entry("inconnu")

    def test_delete_twice(self, journal: Journal) -> None:
        """Supprimer deux fois la même entrée échoue la 2e fois."""
        task = journal.add_task("a")
        journal.delete_entry(task.id)
        with pytest.raises(EntryNotFoundError):
            journal.delete_entry(task.id)


class TestToday:
    """Date du jour du journal."""

    def test_default_provider_is_real_today(self) -> None:
        """Sans fournisseur de date, on utilise la vraie date du jour."""
        assert Journal().add_task("a").log_date == date.today()
