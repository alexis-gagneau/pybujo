"""Tests des vues Daily Log et Monthly Log."""

from datetime import date, time

import pytest

from bujo import Journal
from bujo.entries import Event, Note, Task
from bujo.exceptions import InvalidDateError
from bujo.logs import DailyLog, MonthlyLog, month_start, next_month


class TestMonthHelpers:
    """Fonctions utilitaires sur les mois."""

    def test_month_start(self) -> None:
        """Premier jour du mois."""
        assert month_start(2026, 11) == date(2026, 11, 1)

    @pytest.mark.parametrize(
        ("year", "month"),
        [(2026, 0), (2026, 13), (0, 1), (10000, 1), ("2026", 1), (2026, None)],
    )
    def test_month_start_invalid(self, year: object, month: object) -> None:
        """Année ou mois invalide : InvalidDateError."""
        with pytest.raises(InvalidDateError):
            month_start(year, month)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        ("current", "expected"),
        [
            ((2026, 1), (2026, 2)),
            ((2026, 11), (2026, 12)),
            ((2026, 12), (2027, 1)),
        ],
    )
    def test_next_month(
        self, current: tuple[int, int], expected: tuple[int, int]
    ) -> None:
        """Décembre passe à janvier de l'année suivante."""
        assert next_month(*current) == expected

    def test_next_month_invalid(self) -> None:
        """Un mois invalide est refusé."""
        with pytest.raises(InvalidDateError):
            next_month(2026, 13)


class TestDailyLog:
    """Vue d'un jour."""

    def test_content(self) -> None:
        """Le log classe les entrées par type."""
        day = date(2026, 11, 2)
        done = Task("a", day)
        done.complete()
        todo = Task("b", day)
        event = Event("c", day, day)
        note = Note("d", day)
        log = DailyLog(day, [done, todo, event, note])
        assert log.day == day
        assert len(log) == 4
        assert log.tasks == [done, todo]
        assert log.pending_tasks == [todo]
        assert log.events == [event]
        assert log.notes == [note]

    def test_entries_is_a_copy(self) -> None:
        """Modifier la liste renvoyée ne change pas le log."""
        log = DailyLog(date(2026, 11, 2), [Note("a", "2026-11-02")])
        log.entries.clear()
        assert len(log) == 1


class TestMonthlyLog:
    """Vue d'un mois."""

    def test_invalid_month(self) -> None:
        """Un mois invalide est refusé à la construction."""
        with pytest.raises(InvalidDateError):
            MonthlyLog(2026, 13, [], [])

    def test_basic_properties(self) -> None:
        """Année, mois, tâches et tâches en cours."""
        done = Task("a", "2026-11-02")
        done.complete()
        todo = Task("b", "2026-11-03")
        log = MonthlyLog(2026, 11, [done, todo, Note("n", "2026-11-03")], [])
        assert (log.year, log.month) == (2026, 11)
        assert log.tasks == [done, todo]
        assert log.pending_tasks == [todo]
        assert len(log.entries) == 3

    def test_calendar_sorted(self) -> None:
        """Le calendrier est trié par date, sans heure d'abord."""
        late = Event("tard", "2026-11-01", "2026-11-10", time(18, 0))
        early = Event("tôt", "2026-11-01", "2026-11-10", time(8, 0))
        all_day = Event("journée", "2026-11-01", "2026-11-10")
        first = Event("avant", "2026-11-01", "2026-11-05", time(23, 0))
        log = MonthlyLog(2026, 11, [], [late, early, all_day, first])
        assert [e.name for e in log.calendar] == [
            "avant",
            "journée",
            "tôt",
            "tard",
        ]

    def test_daily_logs(self) -> None:
        """Découpage du mois en jours remplis, dans l'ordre."""
        a = Task("a", "2026-11-05")
        b = Task("b", "2026-11-02")
        c = Task("c", "2026-11-05")
        daily = MonthlyLog(2026, 11, [a, b, c], []).daily_logs()
        assert [d.day for d in daily] == [date(2026, 11, 2), date(2026, 11, 5)]
        assert daily[1].entries == [a, c]


class TestJournalViews:
    """Daily/Monthly Logs construits par le journal."""

    def test_daily_log_defaults_to_today(
        self, journal: Journal, today: date
    ) -> None:
        """Sans argument, on obtient le log du jour."""
        task = journal.add_task("a")
        journal.add_task("b", log_date="2026-11-05")
        log = journal.daily_log()
        assert log.day == today
        assert log.entries == [task]

    def test_daily_log_empty_day(self, journal: Journal) -> None:
        """Un jour sans entrée donne un log vide."""
        assert len(journal.daily_log("2030-01-01")) == 0

    def test_daily_log_invalid_day(self, journal: Journal) -> None:
        """Un jour invalide est refusé."""
        with pytest.raises(InvalidDateError):
            journal.daily_log("demain")

    def test_log_is_a_snapshot(self, journal: Journal) -> None:
        """Un ajout n'apparaît qu'en redemandant la vue."""
        log = journal.daily_log()
        journal.add_task("a")
        assert len(log) == 0
        assert len(journal.daily_log()) == 1

    def test_monthly_log_defaults_to_current_month(
        self, journal: Journal
    ) -> None:
        """Sans argument : mois courant (novembre 2026 dans les tests)."""
        journal.add_task("nov", log_date="2026-11-20")
        journal.add_task("déc", log_date="2026-12-01")
        log = journal.monthly_log()
        assert (log.year, log.month) == (2026, 11)
        assert [e.name for e in log.entries] == ["nov"]

    def test_monthly_log_entries_ordered_by_day(
        self, journal: Journal
    ) -> None:
        """Les entrées du mois sont classées par jour de log."""
        journal.add_task("tard", log_date="2026-11-20")
        journal.add_task("tôt", log_date="2026-11-03")
        names = [e.name for e in journal.monthly_log(2026, 11).entries]
        assert names == ["tôt", "tard"]

    def test_monthly_log_explicit_year_or_month(
        self, journal: Journal
    ) -> None:
        """Année et mois peuvent être donnés séparément."""
        journal.add_task("a", log_date="2027-11-05")
        assert len(journal.monthly_log(year=2027).entries) == 1
        journal.add_task("b", log_date="2026-03-05")
        assert len(journal.monthly_log(month=3).entries) == 1

    def test_monthly_log_invalid(self, journal: Journal) -> None:
        """Un mois invalide est refusé."""
        with pytest.raises(InvalidDateError):
            journal.monthly_log(2026, 13)

    def test_calendar_uses_event_date_not_log_date(
        self, journal: Journal
    ) -> None:
        """Un événement noté en octobre pour novembre est au calendrier."""
        journal.add_event("dentiste", "2026-11-10", log_date="2026-10-28")
        journal.add_event("autre mois", "2026-12-10", log_date="2026-11-02")
        november = journal.monthly_log(2026, 11)
        assert [e.name for e in november.calendar] == ["dentiste"]
        # Il n'est pas dans les *entrées* de novembre (log d'octobre)...
        assert [e.name for e in november.entries] == ["autre mois"]
        # ... mais bien dans celles d'octobre.
        assert len(journal.monthly_log(2026, 10).entries) == 1
