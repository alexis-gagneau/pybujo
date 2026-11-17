"""Tests des signifiants (priorité, idée)."""

import pytest

from bujo import Journal, Signifier
from bujo.entries import Event, Note, Task
from bujo.exceptions import InvalidSignifierError
from bujo.signifiers import to_signifier

DAY = "2026-11-02"


class TestToSignifier:
    """Conversion texte -> signifiant."""

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (Signifier.PRIORITY, Signifier.PRIORITY),
            ("*", Signifier.PRIORITY),
            ("priority", Signifier.PRIORITY),
            ("Priorité", Signifier.PRIORITY),
            (" PRIORITE ", Signifier.PRIORITY),
            ("!", Signifier.IDEA),
            ("idea", Signifier.IDEA),
            ("idée", Signifier.IDEA),
            ("IDEE", Signifier.IDEA),
        ],
    )
    def test_valid(self, value: object, expected: Signifier) -> None:
        """Symbole, nom anglais ou français : tout est reconnu."""
        assert to_signifier(value) is expected  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad", ["?", "", "urgent", None, 3])
    def test_invalid(self, bad: object) -> None:
        """Une valeur inconnue lève InvalidSignifierError."""
        with pytest.raises(InvalidSignifierError):
            to_signifier(bad)  # type: ignore[arg-type]

    def test_symbol(self) -> None:
        """Le symbole est la valeur de l'énumération."""
        assert Signifier.PRIORITY.symbol == "*"
        assert Signifier.IDEA.symbol == "!"


class TestOnEntries:
    """Signifiants portés par les entrées."""

    def test_no_signifier_by_default(self) -> None:
        """Une entrée neuve n'a aucun signifiant."""
        assert Task("x", DAY).signifiers == frozenset()

    @pytest.mark.parametrize("cls", [Task, Note])
    def test_constructor_with_signifiers(self, cls: type) -> None:
        """Le constructeur accepte des signifiants (objet ou texte)."""
        entry = cls("x", DAY, signifiers=["*", Signifier.IDEA])
        assert entry.signifiers == {Signifier.PRIORITY, Signifier.IDEA}

    def test_event_constructor(self) -> None:
        """Un événement peut aussi porter un signifiant."""
        event = Event("x", DAY, DAY, signifiers=["!"])
        assert event.signifiers == {Signifier.IDEA}

    def test_add_and_remove(self) -> None:
        """Ajouter deux fois est sans effet ; retirer aussi."""
        task = Task("x", DAY)
        task.add_signifier("*")
        task.add_signifier(Signifier.PRIORITY)
        assert task.signifiers == {Signifier.PRIORITY}
        task.remove_signifier("*")
        task.remove_signifier("*")
        assert task.signifiers == frozenset()

    def test_invalid_signifier_rejected(self) -> None:
        """Un signifiant inconnu est refusé partout."""
        with pytest.raises(InvalidSignifierError):
            Task("x", DAY, signifiers=["urgent"])
        task = Task("x", DAY)
        with pytest.raises(InvalidSignifierError):
            task.add_signifier("urgent")
        with pytest.raises(InvalidSignifierError):
            task.remove_signifier("urgent")

    def test_signifiers_are_not_shared(self) -> None:
        """L'ensemble renvoyé ne permet pas de modifier l'entrée."""
        task = Task("x", DAY)
        assert isinstance(task.signifiers, frozenset)
        assert not hasattr(task.signifiers, "add")


class TestOnJournal:
    """Signifiants via l'API du journal."""

    def test_add_with_signifiers(self, journal: Journal) -> None:
        """Les trois add_* acceptent des signifiants."""
        task = journal.add_task("a", signifiers=["*"])
        event = journal.add_event("b", DAY, signifiers=["!"])
        note = journal.add_note("c", signifiers=["*", "!"])
        assert task.signifiers == {Signifier.PRIORITY}
        assert event.signifiers == {Signifier.IDEA}
        assert len(note.signifiers) == 2

    def test_invalid_signifier_adds_nothing(self, journal: Journal) -> None:
        """Si un signifiant est invalide, l'entrée n'est pas créée."""
        with pytest.raises(InvalidSignifierError):
            journal.add_task("a", signifiers=["???"])
        assert len(journal) == 0

    def test_add_and_remove_by_id(self, journal: Journal) -> None:
        """On marque et démarque une entrée existante."""
        task = journal.add_task("a")
        journal.add_signifier(task.id, "priority")
        assert task.signifiers == {Signifier.PRIORITY}
        journal.remove_signifier(task.id, Signifier.PRIORITY)
        assert task.signifiers == frozenset()

    def test_unknown_entry(self, journal: Journal) -> None:
        """Marquer une entrée inconnue lève EntryNotFoundError."""
        from bujo.exceptions import EntryNotFoundError

        with pytest.raises(EntryNotFoundError):
            journal.add_signifier("inconnu", "*")
        with pytest.raises(EntryNotFoundError):
            journal.remove_signifier("inconnu", "*")

    def test_signifiers_survive_migration(self, journal: Journal) -> None:
        """Une tâche prioritaire migrée reste prioritaire."""
        task = journal.add_task("a", signifiers=["*", "!"])
        new = journal.migrate_task(task.id, "2026-11-03")
        assert new.signifiers == task.signifiers
        assert new.signifiers is not task.signifiers
