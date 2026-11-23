"""Tests de la planification et du Future Log."""

from datetime import date

import pytest

from bujo import (
    InvalidDateError,
    Journal,
    TaskState,
    format_future_log,
)
from bujo.logs import FutureLog


class TestPlanTask:
    """Planification directe d'une tâche dans le futur."""

    def test_plan_task(self, journal: Journal) -> None:
        """La tâche est créée au log de la date prévue."""
        journal.create_collection("Projet")
        task = journal.plan_task(
            "Déclaration", "2027-02-10", "impôts", ["*"], "Projet"
        )
        assert task.log_date == date(2027, 2, 10)
        assert task.state is TaskState.TODO
        assert task.description == "impôts"
        assert task.collection == "Projet"
        assert len(task.signifiers) == 1

    @pytest.mark.parametrize("target", ["2026-11-02", "2026-10-01"])
    def test_plan_must_be_in_the_future(
        self, journal: Journal, target: str
    ) -> None:
        """Planifier aujourd'hui ou dans le passé est refusé."""
        with pytest.raises(InvalidDateError):
            journal.plan_task("a", target)
        assert len(journal) == 0

    def test_plan_invalid_date(self, journal: Journal) -> None:
        """Une date mal formée est refusée."""
        with pytest.raises(InvalidDateError):
            journal.plan_task("a", "bientôt")


class TestFutureLog:
    """Vue des mois à venir."""

    def test_starts_next_month_and_has_six_months(
        self, journal: Journal
    ) -> None:
        """Par défaut : six mois à partir du mois suivant."""
        log = journal.future_log()
        assert [(m.year, m.month) for m in log.months] == [
            (2026, 12),
            (2027, 1),
            (2027, 2),
            (2027, 3),
            (2027, 4),
            (2027, 5),
        ]

    def test_custom_length(self, journal: Journal) -> None:
        """Le nombre de mois est réglable."""
        assert len(journal.future_log(1).months) == 1
        assert len(journal.future_log(14).months) == 14

    @pytest.mark.parametrize("bad", [0, -1, 2.5, "6", None, True])
    def test_invalid_length(self, journal: Journal, bad: object) -> None:
        """Un nombre de mois invalide est refusé."""
        with pytest.raises(InvalidDateError):
            journal.future_log(bad)  # type: ignore[arg-type]

    def test_content(self, journal: Journal) -> None:
        """Tâches planifiées et événements lointains sont regroupés."""
        current = journal.add_task("courant")  # novembre : hors Future Log
        planned = journal.plan_task("plan", "2027-01-15")
        old = journal.add_task("vieille")
        scheduled = journal.schedule_task(old.id, "2026-12-20")
        journal.add_event("mariage", "2027-03-06", "15:00")
        journal.add_event("rdv", "2026-11-20")  # novembre : hors Future Log

        log = journal.future_log(6)
        assert log.tasks == [scheduled, planned]
        assert current not in log.tasks
        assert [e.name for e in log.calendar] == ["mariage"]
        assert not log.is_empty()

    def test_pending_tasks(self, journal: Journal) -> None:
        """Seules les tâches encore à faire sont "en cours"."""
        done = journal.plan_task("a", "2026-12-05")
        todo = journal.plan_task("b", "2026-12-06")
        journal.complete_task(done.id)
        assert journal.future_log().pending_tasks == [todo]

    def test_empty(self, journal: Journal) -> None:
        """Rien de planifié : le Future Log est vide."""
        journal.add_task("courant")
        assert journal.future_log().is_empty()
        assert FutureLog([]).is_empty()

    def test_far_future_overflow(self) -> None:
        """Dépasser l'année 9999 donne une erreur claire."""
        journal = Journal(today_provider=lambda: date(9999, 12, 1))
        with pytest.raises(InvalidDateError):
            journal.future_log()

    def test_format(self, journal: Journal) -> None:
        """Mise en forme texte du Future Log."""
        journal.plan_task("Vacances", "2027-01-05", signifiers=["!"])
        journal.add_event("Mariage", "2027-01-20")
        text = format_future_log(journal.future_log(2))
        assert text == (
            "== Future Log ==\n\n"
            "== Décembre 2026 ==\n"
            "Calendrier\n"
            "(aucun événement)\n"
            "Tâches\n"
            "(aucune entrée)\n\n"
            "== Janvier 2027 ==\n"
            "Calendrier\n"
            " 20 mer. ○ Mariage\n"
            "Tâches\n"
            "! • Vacances"
        )
