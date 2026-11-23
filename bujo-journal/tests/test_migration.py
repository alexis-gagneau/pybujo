"""Tests des migrations en lot (jour -> jour, mois -> mois)."""

from datetime import date

import pytest

from bujo import Journal
from bujo.entries import TaskState
from bujo.exceptions import EntryNotFoundError, InvalidDateError


class TestMigratePending:
    """Migration des tâches en cours d'un jour vers un autre."""

    def test_only_pending_tasks_move(self, journal: Journal) -> None:
        """Terminées, abandonnées, notes et événements restent en place."""
        todo = journal.add_task("todo", "détail", signifiers=["*"])
        done = journal.add_task("done")
        dropped = journal.add_task("dropped")
        journal.add_note("note")
        journal.add_event("event", "2026-11-10")
        journal.complete_task(done.id)
        journal.abandon_task(dropped.id)

        new_tasks = journal.migrate_pending("2026-11-02", "2026-11-03")

        assert len(new_tasks) == 1
        moved = new_tasks[0]
        assert todo.state is TaskState.MIGRATED
        assert done.state is TaskState.DONE
        assert dropped.state is TaskState.ABANDONED
        assert moved.log_date == date(2026, 11, 3)
        assert (moved.name, moved.description) == ("todo", "détail")
        assert moved.signifiers == todo.signifiers
        # Le jour d'origine n'a plus aucune tâche en cours.
        assert journal.pending_tasks("2026-11-02") == []
        assert journal.pending_tasks("2026-11-03") == [moved]

    def test_nothing_to_migrate(self, journal: Journal) -> None:
        """Sans tâche en cours, on obtient une liste vide."""
        assert journal.migrate_pending("2026-11-02", "2026-11-03") == []
        assert len(journal) == 0

    def test_several_tasks_keep_order(self, journal: Journal) -> None:
        """L'ordre des tâches est conservé à la destination."""
        for name in ("a", "b", "c"):
            journal.add_task(name)
        moved = journal.migrate_pending("2026-11-02", "2026-11-05")
        assert [t.name for t in moved] == ["a", "b", "c"]

    def test_does_not_remigrate_new_tasks(self, journal: Journal) -> None:
        """Les nouvelles tâches ne sont pas migrées à leur tour."""
        journal.add_task("a")
        journal.migrate_pending("2026-11-02", "2026-11-03")
        assert len(journal) == 2

    @pytest.mark.parametrize("target", ["2026-11-02", "2026-11-01"])
    def test_target_must_be_after(
        self, journal: Journal, target: str
    ) -> None:
        """Destination non postérieure : erreur et rien ne bouge."""
        task = journal.add_task("a")
        with pytest.raises(InvalidDateError):
            journal.migrate_pending("2026-11-02", target)
        assert task.state is TaskState.TODO
        assert len(journal) == 1

    def test_invalid_dates(self, journal: Journal) -> None:
        """Dates mal formées refusées."""
        with pytest.raises(InvalidDateError):
            journal.migrate_pending("n'importe quoi", "2026-11-03")
        with pytest.raises(InvalidDateError):
            journal.migrate_pending("2026-11-02", "demain")

    def test_chain_day_after_day(self, journal: Journal) -> None:
        """Une tâche non faite suit le journal de jour en jour."""
        journal.add_task("a")
        journal.migrate_pending("2026-11-02", "2026-11-03")
        journal.migrate_pending("2026-11-03", "2026-11-04")
        pending = journal.pending_tasks()
        assert [t.log_date for t in pending] == [date(2026, 11, 4)]
        assert len(journal) == 3


class TestMigrateMonth:
    """Migration des tâches en cours d'un mois vers le suivant."""

    def test_moves_to_first_of_next_month(self, journal: Journal) -> None:
        """Les tâches de tout le mois arrivent le 1er du mois suivant."""
        a = journal.add_task("a", log_date="2026-11-03")
        b = journal.add_task("b", log_date="2026-11-28", signifiers=["!"])
        done = journal.add_task("done", log_date="2026-11-10")
        journal.complete_task(done.id)
        other_month = journal.add_task("oct", log_date="2026-10-30")

        moved = journal.migrate_month(2026, 11)

        assert [t.name for t in moved] == ["a", "b"]
        assert all(t.log_date == date(2026, 12, 1) for t in moved)
        assert a.state is TaskState.MIGRATED
        assert b.state is TaskState.MIGRATED
        assert done.state is TaskState.DONE
        assert other_month.state is TaskState.TODO
        assert moved[1].signifiers == b.signifiers

    def test_december_goes_to_january(self, journal: Journal) -> None:
        """Décembre migre vers janvier de l'année suivante."""
        journal.add_task("a", log_date="2026-12-31")
        moved = journal.migrate_month(2026, 12)
        assert moved[0].log_date == date(2027, 1, 1)

    def test_empty_month(self, journal: Journal) -> None:
        """Un mois sans tâche en cours ne migre rien."""
        assert journal.migrate_month(2026, 11) == []

    def test_second_call_is_noop(self, journal: Journal) -> None:
        """Migrer deux fois le même mois ne duplique rien."""
        journal.add_task("a", log_date="2026-11-03")
        journal.migrate_month(2026, 11)
        assert journal.migrate_month(2026, 11) == []
        assert len(journal) == 2

    @pytest.mark.parametrize(("year", "month"), [(2026, 0), (2026, 13)])
    def test_invalid_month(
        self, journal: Journal, year: int, month: int
    ) -> None:
        """Mois invalide refusé."""
        with pytest.raises(InvalidDateError):
            journal.migrate_month(year, month)

    def test_last_representable_month(self, journal: Journal) -> None:
        """Décembre 9999 n'a pas de mois suivant : erreur claire."""
        with pytest.raises(InvalidDateError):
            journal.migrate_month(9999, 12)


class TestIndexConsistency:
    """L'index par jour reste cohérent avec le contenu du journal."""

    def test_delete_updates_daily_log(self, journal: Journal) -> None:
        """Une entrée supprimée disparaît de son Daily Log."""
        a = journal.add_task("a")
        b = journal.add_task("b")
        journal.delete_entry(a.id)
        assert journal.daily_log().entries == [b]

    def test_empty_day_removed_from_month(self, journal: Journal) -> None:
        """Un jour vidé n'apparaît plus dans le Monthly Log."""
        task = journal.add_task("a", log_date="2026-11-05")
        journal.delete_entry(task.id)
        assert journal.monthly_log(2026, 11).daily_logs() == []
        assert journal.get_entries("2026-11-05") == []

    def test_delete_unknown_keeps_index(self, journal: Journal) -> None:
        """Un identifiant inconnu ne casse pas l'index."""
        journal.add_task("a")
        with pytest.raises(EntryNotFoundError):
            journal.delete_entry("inconnu")
        assert len(journal.daily_log()) == 1
