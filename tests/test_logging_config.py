"""Tests de la configuration des logs."""

import logging
from pathlib import Path

import pytest

from bujo import Journal, setup_logging, teardown_logging
from bujo.exceptions import EntryNotFoundError, InvalidStateTransitionError


@pytest.fixture(autouse=True)
def _clean_logging():
    """Retire nos handlers après chaque test (et ferme les fichiers)."""
    yield
    teardown_logging()


def _flush() -> None:
    """Force l'écriture des handlers sur disque."""
    for handler in logging.getLogger("bujo").handlers:
        handler.flush()


def test_creates_both_files(tmp_path: Path) -> None:
    """setup_logging crée le dossier et les deux fichiers."""
    target = tmp_path / "sub" / "logs"
    assert setup_logging(target) == target
    assert (target / "debug.log").exists()
    assert (target / "error.log").exists()


def test_debug_file_gets_user_actions(
    tmp_path: Path, journal: Journal
) -> None:
    """Les actions de l'utilisateur sont tracées dans debug.log."""
    setup_logging(tmp_path)
    task = journal.add_task("courses")
    journal.complete_task(task.id)
    _flush()
    content = (tmp_path / "debug.log").read_text(encoding="utf-8")
    assert "Ajout task : courses" in content
    assert "Tâche terminée : courses" in content


def test_error_file_only_gets_errors(
    tmp_path: Path, journal: Journal
) -> None:
    """error.log ne contient que ERROR et CRITICAL."""
    setup_logging(tmp_path)
    task = journal.add_task("courses")
    journal.complete_task(task.id)
    with pytest.raises(InvalidStateTransitionError):
        journal.complete_task(task.id)
    with pytest.raises(EntryNotFoundError):
        journal.get_entry("inconnu")
    _flush()
    errors = (tmp_path / "error.log").read_text(encoding="utf-8")
    assert "ERROR" in errors
    assert "Transition refusée" in errors
    assert "Entrée introuvable" in errors
    assert "INFO" not in errors
    assert "DEBUG" not in errors


def test_idempotent(tmp_path: Path, journal: Journal) -> None:
    """Appeler setup_logging deux fois ne duplique pas les lignes."""
    setup_logging(tmp_path)
    setup_logging(tmp_path)
    journal.add_task("unique")
    _flush()
    content = (tmp_path / "debug.log").read_text(encoding="utf-8")
    assert content.count("Ajout task : unique") == 1


def test_console_option(tmp_path: Path) -> None:
    """L'option console ajoute un handler d'écran."""
    setup_logging(tmp_path, console=True)
    kinds = {type(h).__name__ for h in logging.getLogger("bujo").handlers}
    assert "StreamHandler" in kinds


def test_teardown_keeps_null_handler(tmp_path: Path) -> None:
    """teardown retire nos handlers mais garde le NullHandler."""
    setup_logging(tmp_path)
    teardown_logging()
    handlers = logging.getLogger("bujo").handlers
    assert handlers
    assert all(isinstance(h, logging.NullHandler) for h in handlers)
