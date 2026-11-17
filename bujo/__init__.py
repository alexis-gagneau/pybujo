"""bujo : une bibliothèque Python pour gérer un Bullet Journal.

Exemple rapide::

    from bujo import Journal, format_entries

    journal = Journal()
    task = journal.add_task("Faire les courses", "Pain, lait")
    journal.complete_task(task.id)
    print(format_entries(journal.get_entries()))
"""

import logging

from bujo.display import format_entries, format_entry
from bujo.entries import Entry, Event, Note, Task, TaskState
from bujo.exceptions import (
    BujoError,
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidEntryTypeError,
    InvalidSignifierError,
    InvalidStateTransitionError,
)
from bujo.journal import Journal
from bujo.logging_config import setup_logging, teardown_logging
from bujo.signifiers import Signifier

__version__ = "0.1.0"

# Bonne pratique pour une bibliothèque : sans handler, Python afficherait
# un avertissement "No handlers could be found" chez l'utilisateur.
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = [
    "BujoError",
    "EmptyNameError",
    "Entry",
    "EntryNotFoundError",
    "Event",
    "InvalidDateError",
    "InvalidEntryTypeError",
    "InvalidSignifierError",
    "InvalidStateTransitionError",
    "Journal",
    "Note",
    "Signifier",
    "Task",
    "TaskState",
    "format_entries",
    "format_entry",
    "setup_logging",
    "teardown_logging",
]
