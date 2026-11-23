"""Mise en forme texte des entrées et des logs.

La bibliothèque ne fait jamais de ``print`` : elle renvoie des chaînes,
et c'est à l'application qui l'utilise (CLI, web...) de décider quoi en
faire. Ça sépare l'affichage de la logique métier et rend ces fonctions
faciles à tester.
"""

from __future__ import annotations

from collections.abc import Iterable

from datetime import date

from bujo.collection import Collection
from bujo.entries import Entry, Event
from bujo.index import JournalIndex
from bujo.logs import DailyLog, FutureLog, MonthlyLog
from bujo.signifiers import Signifier

# Noms en français écrits "à la main" plutôt que via le module locale :
# ``locale`` dépend de la configuration de la machine (et n'a pas
# forcément le français installé), ce qui rendrait les tests fragiles.
_WEEKDAYS = (
    "lundi",
    "mardi",
    "mercredi",
    "jeudi",
    "vendredi",
    "samedi",
    "dimanche",
)
_MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


def day_title(day: date) -> str:
    """Titre français d'un jour : ``Lundi 2 novembre 2026``."""
    return (
        f"{_WEEKDAYS[day.weekday()].capitalize()} {day.day} "
        f"{_MONTHS[day.month - 1]} {day.year}"
    )


def month_title(year: int, month: int) -> str:
    """Titre français d'un mois : ``Novembre 2026``."""
    return f"{_MONTHS[month - 1].capitalize()} {year}"


def format_entry(
    entry: Entry,
    show_id: bool = False,
    show_description: bool = False,
) -> str:
    """Met une entrée en forme sur une ligne, avec son symbole.

    Les signifiants sont placés devant le symbole, comme sur papier :
    ``* • Rendre le rapport`` pour une tâche prioritaire.

    :param entry: l'entrée à afficher.
    :param show_id: ajoute l'identifiant entre crochets.
    :param show_description: ajoute la description si elle existe.
    :return: la ligne de texte.
    """
    # On itère sur l'énumération (et pas sur l'ensemble) pour avoir un
    # ordre stable : "*" toujours avant "!".
    prefix = "".join(
        sig.symbol for sig in Signifier if sig in entry.signifiers
    )
    line = f"{prefix + ' ' if prefix else ''}{entry.symbol} {entry.name}"
    if isinstance(entry, Event):
        when = entry.event_date.isoformat()
        if entry.event_time is not None:
            when += f" {entry.event_time.strftime('%H:%M')}"
        line += f" ({when})"
    if show_description and entry.description:
        line += f" : {entry.description}"
    if show_id:
        line += f" [{entry.id}]"
    return line


def format_entries(
    entries: Iterable[Entry],
    show_id: bool = False,
    show_description: bool = False,
) -> str:
    """Met plusieurs entrées en forme, une par ligne.

    :param entries: les entrées à afficher.
    :return: le texte, ou ``"(aucune entrée)"`` si la liste est vide.
    """
    lines = [
        format_entry(e, show_id=show_id, show_description=show_description)
        for e in entries
    ]
    return "\n".join(lines) if lines else "(aucune entrée)"


def format_daily_log(
    log: DailyLog,
    show_id: bool = False,
    show_description: bool = False,
) -> str:
    """Affiche un Daily Log avec les symboles du rapid logging.

    Exemple::

        == Lundi 2 novembre 2026 ==
        * • Rendre le rapport
        ○ Dentiste (2026-11-10 14:30)
        – Idée de projet

    :param log: le log à afficher.
    :return: le texte, titre compris.
    """
    body = format_entries(
        log.entries, show_id=show_id, show_description=show_description
    )
    return f"== {day_title(log.day)} ==\n{body}"


def format_monthly_log(
    log: MonthlyLog,
    show_id: bool = False,
    show_description: bool = False,
) -> str:
    """Affiche un Monthly Log : calendrier puis liste des tâches.

    Exemple::

        == Novembre 2026 ==
        Calendrier
         10 mar. ○ Dentiste (14:30)
        Tâches
        * • Rendre le rapport

    :param log: le log à afficher.
    :return: le texte, titre compris.
    """
    lines = [f"== {month_title(log.year, log.month)} ==", "Calendrier"]
    if log.calendar:
        lines.extend(format_calendar_line(event) for event in log.calendar)
    else:
        lines.append("(aucun événement)")
    lines.append("Tâches")
    lines.append(
        format_entries(
            log.tasks,
            show_id=show_id,
            show_description=show_description,
        )
    )
    return "\n".join(lines)


def format_calendar_line(event: Event) -> str:
    """Ligne de calendrier : jour, abréviation, symbole, nom, heure."""
    day = event.event_date
    weekday = _WEEKDAYS[day.weekday()][:3]
    line = f"{day.day:>3} {weekday}. {event.symbol} {event.name}"
    if event.event_time is not None:
        line += f" ({event.event_time.strftime('%H:%M')})"
    return line


def format_future_log(
    log: FutureLog,
    show_id: bool = False,
    show_description: bool = False,
) -> str:
    """Affiche le Future Log : un Monthly Log par mois à venir.

    :param log: le Future Log à afficher.
    :return: le texte, titre compris.
    """
    parts = [
        format_monthly_log(
            month, show_id=show_id, show_description=show_description
        )
        for month in log.months
    ]
    return "\n\n".join(["== Future Log =="] + parts)


def format_index(index: JournalIndex) -> str:
    """Affiche l'Index : logs par mois et par jour, puis collections.

    Exemple::

        == Index ==
        Logs
          Novembre 2026 (3)
            2026-11-02 (2)
            2026-11-03 (1)
        Collections
          Lecture (4)

    :param index: l'index à afficher.
    :return: le texte, titre compris.
    """
    lines = ["== Index ==", "Logs"]
    if not index.months:
        lines.append("  (aucun log)")
    for month in index.months:
        lines.append(
            f"  {month_title(month.year, month.month)} ({month.count})"
        )
        for day in month.days:
            lines.append(f"    {day.day.isoformat()} ({day.count})")
    lines.append("Collections")
    if not index.collections:
        lines.append("  (aucune collection)")
    for item in index.collections:
        lines.append(f"  {item.name} ({item.count})")
    return "\n".join(lines)


def format_collection(
    collection: Collection,
    entries: Iterable[Entry],
    show_id: bool = False,
    show_description: bool = False,
) -> str:
    """Affiche une collection : son titre puis ses entrées.

    :param collection: la collection.
    :param entries: ses entrées (voir ``Journal.collection_entries``).
    :return: le texte, titre compris.
    """
    body = format_entries(
        entries, show_id=show_id, show_description=show_description
    )
    return f"== {collection.name} ==\n{body}"
