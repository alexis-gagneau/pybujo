"""bujo : une bibliothèque Python pour gérer un Bullet Journal.

Exemple rapide::

    from bujo import Journal, format_daily_log

    journal = Journal()
    task = journal.add_task("Faire les courses", "Pain, lait")
    journal.complete_task(task.id)
    print(format_daily_log(journal.daily_log()))
"""

import logging

from bujo.collection import Collection
from bujo.display import (
    format_collection,
    format_daily_log,
    format_entries,
    format_entry,
    format_future_log,
    format_index,
    format_monthly_log,
)
from bujo.entries import Entry, Event, Note, Task, TaskState
from bujo.exceptions import (
    BujoError,
    CollectionNotFoundError,
    DuplicateCollectionError,
    DuplicateEntryError,
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidEntryTypeError,
    InvalidFileFormatError,
    InvalidSearchError,
    InvalidSignifierError,
    InvalidStateTransitionError,
    StorageError,
)
from bujo.export import (
    collection_to_markdown,
    daily_log_to_markdown,
    monthly_log_to_markdown,
    save_markdown,
)
from bujo.index import JournalIndex
from bujo.journal import Journal
from bujo.logging_config import setup_logging, teardown_logging
from bujo.logs import DailyLog, FutureLog, MonthlyLog
from bujo.signifiers import Signifier
from bujo.search import search_entries
from bujo.storage import load_journal, save_journal

__version__ = "0.3.0"

# Bonne pratique pour une bibliothèque : sans handler, Python afficherait
# un avertissement "No handlers could be found" chez l'utilisateur.
logging.getLogger(__name__).addHandler(logging.NullHandler())

__all__ = [
    "BujoError",
    "Collection",
    "CollectionNotFoundError",
    "DailyLog",
    "DuplicateCollectionError",
    "DuplicateEntryError",
    "EmptyNameError",
    "Entry",
    "EntryNotFoundError",
    "Event",
    "FutureLog",
    "InvalidDateError",
    "InvalidEntryTypeError",
    "InvalidFileFormatError",
    "InvalidSearchError",
    "InvalidSignifierError",
    "InvalidStateTransitionError",
    "Journal",
    "JournalIndex",
    "MonthlyLog",
    "Note",
    "Signifier",
    "StorageError",
    "Task",
    "TaskState",
    "collection_to_markdown",
    "daily_log_to_markdown",
    "format_collection",
    "format_daily_log",
    "format_entries",
    "format_entry",
    "format_future_log",
    "format_index",
    "format_monthly_log",
    "load_journal",
    "monthly_log_to_markdown",
    "save_journal",
    "save_markdown",
    "search_entries",
    "setup_logging",
    "teardown_logging",
]
