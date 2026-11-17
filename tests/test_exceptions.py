"""Tests de la hiérarchie d'exceptions."""

import pytest

from bujo.exceptions import (
    BujoError,
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidEntryTypeError,
    InvalidSignifierError,
    InvalidStateTransitionError,
)


@pytest.mark.parametrize(
    "exc",
    [
        EmptyNameError(),
        InvalidDateError("x"),
        EntryNotFoundError("id"),
        InvalidEntryTypeError("id", "task", "note"),
        InvalidStateTransitionError("done", "todo"),
        InvalidSignifierError("?"),
    ],
)
def test_all_inherit_from_bujo_error(exc: Exception) -> None:
    """Un seul ``except BujoError`` attrape toutes nos erreurs."""
    with pytest.raises(BujoError):
        raise exc


def test_builtin_compatibility() -> None:
    """Certaines erreurs restent attrapables comme des natives."""
    assert issubclass(EmptyNameError, ValueError)
    assert issubclass(InvalidDateError, ValueError)
    assert issubclass(EntryNotFoundError, LookupError)
    assert issubclass(InvalidEntryTypeError, TypeError)
    assert issubclass(InvalidSignifierError, ValueError)


def test_messages_and_attributes() -> None:
    """Les exceptions gardent leurs données et ont un message clair."""
    err = InvalidEntryTypeError("abc", "task", "note")
    assert (err.entry_id, err.expected, err.actual) == ("abc", "task", "note")
    assert "note" in str(err)
    assert "abc" in str(EntryNotFoundError("abc"))


def test_signifier_error_keeps_value() -> None:
    """L'erreur de signifiant garde la valeur refusée."""
    err = InvalidSignifierError("urgent")
    assert err.value == "urgent"
    assert "urgent" in str(err)
