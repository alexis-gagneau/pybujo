"""Daily Logs et Monthly Logs : les deux vues du journal.

Dans un Bullet Journal papier, les entrées sont réparties sur des pages :
une page par jour (Daily Log) et une page par mois (Monthly Log, avec un
calendrier des événements et la liste des tâches du mois).

Choix de conception : ``Journal`` garde la vérité (toutes les entrées) et
ces classes sont des **vues instantanées** construites à la demande. On
évite ainsi de stocker la même entrée à deux endroits (log du jour *et*
log du mois), ce qui aurait obligé à les garder synchronisés à chaque
suppression ou migration. Les *entrées* d'une vue restent les vrais
objets (un changement d'état s'y voit), mais la *liste* des entrées est
figée : pour voir un ajout, on redemande la vue au journal.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, time

from bujo.entries import Entry, Event, Note, Task
from bujo.exceptions import InvalidDateError


def month_start(year: int, month: int) -> date:
    """Retourne le premier jour d'un mois, en validant ``year``/``month``.

    :raises InvalidDateError: si l'année ou le mois est invalide.
    """
    try:
        return date(year, month, 1)
    except (TypeError, ValueError) as exc:
        raise InvalidDateError(
            f"Mois invalide : année={year!r}, mois={month!r}."
        ) from exc


def next_month(year: int, month: int) -> tuple[int, int]:
    """Retourne ``(année, mois)`` du mois suivant.

    Décembre passe à janvier de l'année suivante : c'est le seul cas où
    l'année change, et le piège classique de ``month + 1``.
    """
    month_start(year, month)  # validation
    if month == 12:
        return year + 1, 1
    return year, month + 1


class DailyLog:
    """Vue des entrées d'un jour."""

    def __init__(self, day: date, entries: Iterable[Entry]) -> None:
        """Crée la vue d'un jour.

        :param day: le jour du log.
        :param entries: les entrées de ce jour.
        """
        self._day = day
        self._entries: list[Entry] = list(entries)

    def __len__(self) -> int:
        """Nombre d'entrées du log."""
        return len(self._entries)

    @property
    def day(self) -> date:
        """Le jour du log."""
        return self._day

    @property
    def entries(self) -> list[Entry]:
        """Toutes les entrées, dans l'ordre d'ajout (copie)."""
        return list(self._entries)

    @property
    def tasks(self) -> list[Task]:
        """Les tâches du jour, quel que soit leur état."""
        return [e for e in self._entries if isinstance(e, Task)]

    @property
    def pending_tasks(self) -> list[Task]:
        """Les tâches du jour encore à faire."""
        return [t for t in self.tasks if t.is_pending]

    @property
    def events(self) -> list[Event]:
        """Les événements écrits ce jour-là."""
        return [e for e in self._entries if isinstance(e, Event)]

    @property
    def notes(self) -> list[Note]:
        """Les notes du jour."""
        return [e for e in self._entries if isinstance(e, Note)]


class MonthlyLog:
    """Vue d'un mois : entrées du mois et calendrier des événements."""

    def __init__(
        self,
        year: int,
        month: int,
        entries: Iterable[Entry],
        calendar: Iterable[Event],
    ) -> None:
        """Crée la vue d'un mois.

        :param year: l'année.
        :param month: le mois (1 à 12).
        :param entries: les entrées dont le log tombe dans ce mois.
        :param calendar: les événements qui *ont lieu* ce mois-ci.
        :raises InvalidDateError: si l'année ou le mois est invalide.
        """
        month_start(year, month)
        self._year = year
        self._month = month
        self._entries: list[Entry] = list(entries)
        # Le calendrier est trié par date puis par heure. Un événement
        # sans heure est placé avant ceux de la même journée qui ont une
        # heure (time.min = 00:00), ce qui correspond à l'usage papier :
        # on écrit d'abord ce qui dure toute la journée.
        self._calendar: list[Event] = sorted(
            calendar,
            key=lambda e: (e.event_date, e.event_time or time.min),
        )

    @property
    def year(self) -> int:
        """L'année du log."""
        return self._year

    @property
    def month(self) -> int:
        """Le mois du log (1 à 12)."""
        return self._month

    @property
    def entries(self) -> list[Entry]:
        """Entrées du mois, classées par jour de log (copie)."""
        return list(self._entries)

    @property
    def tasks(self) -> list[Task]:
        """Les tâches du mois, quel que soit leur état."""
        return [e for e in self._entries if isinstance(e, Task)]

    @property
    def pending_tasks(self) -> list[Task]:
        """Les tâches du mois encore à faire."""
        return [t for t in self.tasks if t.is_pending]

    @property
    def calendar(self) -> list[Event]:
        """Événements qui ont lieu ce mois-ci, dans l'ordre (copie)."""
        return list(self._calendar)

    def daily_logs(self) -> list[DailyLog]:
        """Découpe le mois en Daily Logs (seulement les jours remplis)."""
        by_day: dict[date, list[Entry]] = {}
        for entry in self._entries:
            by_day.setdefault(entry.log_date, []).append(entry)
        return [DailyLog(day, by_day[day]) for day in sorted(by_day)]


class FutureLog:
    """Vue des mois à venir : ce qui est planifié plus tard.

    Le Future Log couvre les mois *après* le mois courant. Il n'a pas de
    stockage propre : une tâche planifiée est simplement une tâche dont
    le log tombe dans un mois futur, et un événement lointain est un
    événement dont la date tombe dans un mois futur. Le Future Log les
    regroupe mois par mois, en réutilisant :class:`MonthlyLog`.
    """

    def __init__(self, months: Iterable[MonthlyLog]) -> None:
        """Crée la vue à partir de Monthly Logs consécutifs.

        :param months: les mois à venir, dans l'ordre chronologique.
        """
        self._months: list[MonthlyLog] = list(months)

    @property
    def months(self) -> list[MonthlyLog]:
        """Les mois couverts, dans l'ordre (copie)."""
        return list(self._months)

    @property
    def tasks(self) -> list[Task]:
        """Toutes les tâches planifiées sur ces mois."""
        return [t for m in self._months for t in m.tasks]

    @property
    def pending_tasks(self) -> list[Task]:
        """Les tâches planifiées encore à faire."""
        return [t for t in self.tasks if t.is_pending]

    @property
    def calendar(self) -> list[Event]:
        """Tous les événements à venir, dans l'ordre chronologique."""
        return [e for m in self._months for e in m.calendar]

    def is_empty(self) -> bool:
        """Vrai si aucun mois ne contient ni entrée ni événement."""
        return not any(m.entries or m.calendar for m in self._months)
