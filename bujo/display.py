"""Mise en forme texte des entrées.

La bibliothèque ne fait jamais de ``print`` : elle renvoie des chaînes,
et c'est à l'application qui l'utilise (CLI, web...) de décider quoi en
faire. Ça sépare l'affichage de la logique métier et rend ces fonctions
faciles à tester.
"""

from __future__ import annotations

from collections.abc import Iterable

from bujo.entries import Entry, Event


def format_entry(
    entry: Entry,
    show_id: bool = False,
    show_description: bool = False,
) -> str:
    """Met une entrée en forme sur une ligne, avec son symbole.

    Exemple : ``• Faire les courses``.

    :param entry: l'entrée à afficher.
    :param show_id: ajoute l'identifiant entre crochets.
    :param show_description: ajoute la description si elle existe.
    :return: la ligne de texte.
    """
    line = f"{entry.symbol} {entry.name}"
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
