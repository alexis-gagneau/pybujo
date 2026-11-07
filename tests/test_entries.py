"""Tests du modèle objet : entrées, tâches, événements, notes."""

from datetime import date, datetime, time

import pytest

from bujo.entries import Entry, Event, Note, Task, TaskState
from bujo.exceptions import (
    EmptyNameError,
    InvalidDateError,
    InvalidStateTransitionError,
)

DAY = date(2026, 11, 2)


class TestEntryBase:
    """Comportements communs à toutes les entrées."""

    def test_entry_is_abstract(self) -> None:
        """On ne peut pas instancier la classe abstraite Entry."""
        with pytest.raises(TypeError):
            Entry("x", DAY)  # type: ignore[abstract]

    def test_unique_ids_for_same_name(self) -> None:
        """Deux entrées de même nom ont des identifiants différents."""
        a, b = Task("courses", DAY), Task("courses", DAY)
        assert a.id != b.id
        assert a != b

    def test_equality_based_on_id(self) -> None:
        """Deux objets avec le même id sont égaux."""
        a = Task("courses", DAY, entry_id="abc")
        b = Task("autre nom", DAY, entry_id="abc")
        assert a == b
        assert hash(a) == hash(b)
        assert len({a, b}) == 1

    def test_not_equal_to_other_types(self) -> None:
        """Comparer à un objet non-Entry donne False."""
        assert Task("x", DAY) != "x"

    def test_attributes(self) -> None:
        """Les attributs minimaux demandés par le sujet sont présents."""
        created = datetime(2026, 11, 2, 8, 0)
        task = Task("courses", DAY, "pain", created_at=created)
        assert task.name == "courses"
        assert task.description == "pain"
        assert task.log_date == DAY
        assert task.created_at == created
        assert task.state is TaskState.TODO

    def test_created_at_defaults_to_now(self) -> None:
        """Sans date imposée, created_at est la date de création."""
        before = datetime.now()
        task = Task("x", DAY)
        assert before <= task.created_at <= datetime.now()

    def test_description_defaults_to_empty(self) -> None:
        """La description est optionnelle."""
        assert Task("x", DAY).description == ""
        assert Task("x", DAY, None).description == ""  # type: ignore

    def test_log_date_accepts_iso_string(self) -> None:
        """La date du log peut être donnée en texte ISO."""
        assert Task("x", "2026-11-02").log_date == DAY

    def test_invalid_log_date(self) -> None:
        """Une date de log invalide est refusée."""
        with pytest.raises(InvalidDateError):
            Task("x", "pas une date")

    def test_empty_name_rejected(self) -> None:
        """Un nom vide est refusé à la création."""
        with pytest.raises(EmptyNameError):
            Task("   ", DAY)

    def test_rename_validates(self) -> None:
        """Renommer applique la même validation."""
        task = Task("x", DAY)
        task.name = "  nouveau  "
        assert task.name == "nouveau"
        with pytest.raises(EmptyNameError):
            task.name = ""
        assert task.name == "nouveau"

    def test_set_description(self) -> None:
        """La description est modifiable et nettoyée."""
        task = Task("x", DAY)
        task.description = "  détail  "
        assert task.description == "détail"
        task.description = None  # type: ignore[assignment]
        assert task.description == ""

    def test_read_only_attributes(self) -> None:
        """id, log_date et created_at ne sont pas modifiables."""
        task = Task("x", DAY)
        for attr in ("id", "log_date", "created_at"):
            with pytest.raises(AttributeError):
                setattr(task, attr, "autre")

    def test_repr(self) -> None:
        """Le repr contient le type, le nom et la date."""
        text = repr(Task("courses", DAY, entry_id="abc"))
        assert "Task" in text
        assert "courses" in text
        assert "2026-11-02" in text


class TestTaskLifecycle:
    """Cycle de vie d'une tâche."""

    def test_new_task_is_pending(self) -> None:
        """Une tâche neuve est à faire."""
        task = Task("x", DAY)
        assert task.state is TaskState.TODO
        assert task.is_pending
        assert task.kind == "task"

    @pytest.mark.parametrize(
        ("action", "expected"),
        [
            ("complete", TaskState.DONE),
            ("migrate", TaskState.MIGRATED),
            ("schedule", TaskState.SCHEDULED),
            ("abandon", TaskState.ABANDONED),
        ],
    )
    def test_valid_transitions_from_todo(
        self, action: str, expected: TaskState
    ) -> None:
        """Depuis TODO, les quatre transitions sont autorisées."""
        task = Task("x", DAY)
        getattr(task, action)()
        assert task.state is expected
        assert not task.is_pending

    @pytest.mark.parametrize(
        "first", ["complete", "migrate", "schedule", "abandon"]
    )
    @pytest.mark.parametrize(
        "second", ["complete", "migrate", "schedule", "abandon"]
    )
    def test_no_transition_out_of_final_state(
        self, first: str, second: str
    ) -> None:
        """Une fois sortie de TODO, une tâche ne peut plus changer."""
        task = Task("x", DAY)
        getattr(task, first)()
        state_before = task.state
        with pytest.raises(InvalidStateTransitionError) as info:
            getattr(task, second)()
        assert task.state is state_before
        assert info.value.current == state_before.value

    def test_complete_abandoned_task_forbidden(self) -> None:
        """Cas cité par le sujet : terminer une tâche abandonnée."""
        task = Task("x", DAY)
        task.abandon()
        with pytest.raises(InvalidStateTransitionError):
            task.complete()

    def test_transition_error_message(self) -> None:
        """Le message d'erreur cite les deux états."""
        task = Task("x", DAY)
        task.complete()
        with pytest.raises(InvalidStateTransitionError, match="done"):
            task.abandon()

    def test_refused_transition_is_logged_as_error(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Une transition refusée laisse une trace de niveau ERROR."""
        task = Task("x", DAY)
        task.complete()
        with caplog.at_level("ERROR", logger="bujo"):
            with pytest.raises(InvalidStateTransitionError):
                task.complete()
        assert any(r.levelname == "ERROR" for r in caplog.records)

    @pytest.mark.parametrize(
        ("state", "symbol"),
        [
            (TaskState.TODO, "•"),
            (TaskState.DONE, "×"),
            (TaskState.MIGRATED, ">"),
            (TaskState.SCHEDULED, "<"),
            (TaskState.ABANDONED, "~"),
        ],
    )
    def test_symbol_follows_state(
        self, state: TaskState, symbol: str
    ) -> None:
        """Le symbole affiché dépend de l'état de la tâche."""
        assert Task("x", DAY, state=state).symbol == symbol

    def test_state_is_read_only(self) -> None:
        """L'état ne se change que par les méthodes d'action."""
        with pytest.raises(AttributeError):
            Task("x", DAY).state = TaskState.DONE  # type: ignore


class TestEvent:
    """Tests des événements."""

    def test_with_date_only(self) -> None:
        """Un événement peut n'avoir qu'une date."""
        event = Event("dentiste", DAY, "2026-11-10")
        assert event.event_date == date(2026, 11, 10)
        assert event.event_time is None
        assert event.kind == "event"
        assert event.symbol == "○"

    def test_with_time(self) -> None:
        """L'heure est optionnelle mais acceptée (objet ou texte)."""
        assert Event("a", DAY, DAY, time(9, 0)).event_time == time(9, 0)
        assert Event("a", DAY, DAY, "14:30").event_time == time(14, 30)

    def test_event_date_differs_from_log_date(self) -> None:
        """La date de l'événement est distincte de celle du log."""
        event = Event("a", DAY, date(2026, 12, 1))
        assert event.log_date == DAY
        assert event.event_date == date(2026, 12, 1)

    def test_invalid_date(self) -> None:
        """Une date d'événement invalide est refusée."""
        with pytest.raises(InvalidDateError):
            Event("a", DAY, "31/12/2026")

    def test_invalid_time(self) -> None:
        """Une heure invalide est refusée."""
        with pytest.raises(InvalidDateError):
            Event("a", DAY, DAY, "25:99")

    def test_has_no_task_actions(self) -> None:
        """Un événement n'a pas de méthode complete()."""
        assert not hasattr(Event("a", DAY, DAY), "complete")


class TestNote:
    """Tests des notes."""

    def test_note(self) -> None:
        """Une note a son type et son symbole."""
        note = Note("idée", DAY, "à creuser")
        assert note.kind == "note"
        assert note.symbol == "–"
        assert note.description == "à creuser"

    def test_has_no_task_actions(self) -> None:
        """Une note ne se migre pas : la méthode n'existe pas."""
        assert not hasattr(Note("a", DAY), "migrate")
