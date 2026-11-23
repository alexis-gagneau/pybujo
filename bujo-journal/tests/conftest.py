"""Fixtures partagées par les tests."""

from datetime import date

import pytest

from bujo import Journal

TODAY = date(2026, 11, 2)


@pytest.fixture
def today() -> date:
    """Date du jour fixe, pour des tests reproductibles."""
    return TODAY


@pytest.fixture
def journal(today: date) -> Journal:
    """Journal vide dont "aujourd'hui" est toujours le 2 nov. 2026."""
    return Journal(today_provider=lambda: today)
