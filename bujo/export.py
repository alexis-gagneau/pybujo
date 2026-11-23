"""Export au format Markdown : un jour, un mois, une collection.

Les textes saisis par l'utilisateur sont **échappés** avant d'être mis
dans le Markdown. Sans ça, un nom de tâche comme ``<script>`` ou
``[lien](http://...)`` serait interprété par le logiciel qui affiche le
fichier (balise HTML, lien déguisé...). Même si c'est "son" journal, un
export peut être partagé ou relu ailleurs.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from bujo.collection import Collection
from bujo.display import (
    day_title,
    format_calendar_line,
    format_entry,
    month_title,
)
from bujo.entries import Entry
from bujo.fileio import atomic_write_text
from bujo.logs import DailyLog, MonthlyLog

# Caractères ayant un sens en Markdown (ou en HTML intégré).
_SPECIAL = "\\`*_[]<>#|~"


def escape_markdown(text: str) -> str:
    """Neutralise les caractères spéciaux Markdown/HTML d'un texte.

    Les retours à la ligne sont aussi aplatis : une entrée tient sur une
    seule ligne de liste, sinon un nom multiligne casserait la mise en
    page (ou ouvrirait un nouveau bloc).

    :param text: texte brut saisi par l'utilisateur.
    :return: texte sûr à insérer dans un document Markdown.
    """
    flat = " ".join(text.split())
    return "".join("\\" + c if c in _SPECIAL else c for c in flat)


def _entry_item(entry: Entry) -> str:
    """Ligne de liste Markdown pour une entrée (symboles compris)."""
    return "- " + escape_markdown(format_entry(entry, show_description=True))


def _items(entries: Iterable[Entry]) -> str:
    """Liste Markdown d'entrées, ou une mention si elle est vide."""
    lines = [_entry_item(e) for e in entries]
    return "\n".join(lines) if lines else "_Aucune entrée._"


def daily_log_to_markdown(log: DailyLog) -> str:
    """Exporte un Daily Log en Markdown.

    :param log: le log à exporter.
    :return: le document Markdown (se termine par un retour à la ligne).
    """
    return f"# {day_title(log.day)}\n\n{_items(log.entries)}\n"


def monthly_log_to_markdown(log: MonthlyLog) -> str:
    """Exporte un Monthly Log en Markdown (calendrier puis tâches).

    :param log: le log à exporter.
    :return: le document Markdown.
    """
    if log.calendar:
        calendar = "\n".join(
            "- " + escape_markdown(format_calendar_line(e))
            for e in log.calendar
        )
    else:
        calendar = "_Aucun événement._"
    return (
        f"# {month_title(log.year, log.month)}\n\n"
        f"## Calendrier\n\n{calendar}\n\n"
        f"## Tâches\n\n{_items(log.tasks)}\n"
    )


def collection_to_markdown(
    collection: Collection, entries: Iterable[Entry]
) -> str:
    """Exporte une collection en Markdown.

    :param collection: la collection.
    :param entries: ses entrées (voir ``Journal.collection_entries``).
    :return: le document Markdown.
    """
    parts = [f"# {escape_markdown(collection.name)}", ""]
    if collection.description:
        parts += [escape_markdown(collection.description), ""]
    parts += [_items(entries), ""]
    return "\n".join(parts)


def save_markdown(text: str, path: str | Path) -> Path:
    """Écrit un export Markdown dans un fichier (droits 644, atomique).

    :param text: le Markdown produit par une des fonctions ``*_to_markdown``.
    :param path: le fichier de destination.
    :raises StorageError: si l'écriture est impossible.
    """
    return atomic_write_text(path, text, private=False)
