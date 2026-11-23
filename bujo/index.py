"""L'Index : la table des matières du journal.

Sur papier, l'index dit où trouver chaque log et chaque collection. Ici
il liste les mois et les jours qui contiennent des entrées, et les
collections avec leur nombre d'entrées.

Ces classes sont des données pures (dataclasses figées) : l'index est
construit par ``Journal.index()`` et ne se modifie pas à la main.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class DayIndex:
    """Un jour du journal et son nombre d'entrées."""

    day: date
    count: int


@dataclass(frozen=True)
class MonthIndex:
    """Un mois du journal, avec ses jours remplis."""

    year: int
    month: int
    days: tuple[DayIndex, ...]

    @property
    def count(self) -> int:
        """Nombre total d'entrées du mois."""
        return sum(d.count for d in self.days)


@dataclass(frozen=True)
class CollectionIndex:
    """Une collection et son nombre d'entrées."""

    name: str
    description: str
    count: int


@dataclass(frozen=True)
class JournalIndex:
    """Index complet : logs par mois puis par jour, et collections."""

    months: tuple[MonthIndex, ...]
    collections: tuple[CollectionIndex, ...]
