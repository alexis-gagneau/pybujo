"""Tests des fonctions de validation."""

from datetime import date, datetime, time

import pytest

from bujo.exceptions import EmptyNameError, InvalidDateError
from bujo.validators import clean_name, to_date, to_time


class TestCleanName:
    """Tests de ``clean_name``."""

    def test_strips_spaces(self) -> None:
        """Les espaces autour du nom sont retirés."""
        assert clean_name("  courses  ") == "courses"

    @pytest.mark.parametrize("bad", ["", "   ", "\t\n", None, 42])
    def test_rejects_empty_or_non_string(self, bad: object) -> None:
        """Un nom vide ou non textuel est refusé."""
        with pytest.raises(EmptyNameError):
            clean_name(bad)  # type: ignore[arg-type]


class TestToDate:
    """Tests de ``to_date``."""

    def test_accepts_date(self) -> None:
        """Une date est renvoyée telle quelle."""
        assert to_date(date(2026, 1, 5)) == date(2026, 1, 5)

    def test_accepts_iso_string(self) -> None:
        """Une chaîne ISO est convertie."""
        assert to_date("2026-01-05") == date(2026, 1, 5)

    @pytest.mark.parametrize("bad", ["05/01/2026", "2026-13-01", "abc", ""])
    def test_rejects_bad_string(self, bad: str) -> None:
        """Une chaîne mal formée ou impossible est refusée."""
        with pytest.raises(InvalidDateError):
            to_date(bad)

    def test_rejects_datetime(self) -> None:
        """Un datetime n'est pas accepté comme une date."""
        with pytest.raises(InvalidDateError):
            to_date(datetime(2026, 1, 5, 10, 0))

    @pytest.mark.parametrize("bad", [None, 20260105, 3.14])
    def test_rejects_other_types(self, bad: object) -> None:
        """Les autres types sont refusés."""
        with pytest.raises(InvalidDateError):
            to_date(bad)  # type: ignore[arg-type]


class TestToTime:
    """Tests de ``to_time``."""

    def test_accepts_time(self) -> None:
        """Une heure est renvoyée telle quelle."""
        assert to_time(time(9, 30)) == time(9, 30)

    def test_accepts_string(self) -> None:
        """Une chaîne HH:MM est convertie."""
        assert to_time("09:30") == time(9, 30)

    @pytest.mark.parametrize("bad", ["25:00", "midi", ""])
    def test_rejects_bad_string(self, bad: str) -> None:
        """Une chaîne invalide est refusée."""
        with pytest.raises(InvalidDateError):
            to_time(bad)

    @pytest.mark.parametrize("bad", [None, 930])
    def test_rejects_other_types(self, bad: object) -> None:
        """Les autres types sont refusés."""
        with pytest.raises(InvalidDateError):
            to_time(bad)  # type: ignore[arg-type]
