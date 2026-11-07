"""Tests de la mise en forme texte."""

from bujo import Journal, format_entries, format_entry


def test_format_task(journal: Journal) -> None:
    """Une tâche s'affiche avec son symbole."""
    task = journal.add_task("courses")
    assert format_entry(task) == "• courses"


def test_symbol_changes_with_state(journal: Journal) -> None:
    """Le symbole suit l'état de la tâche."""
    task = journal.add_task("courses")
    journal.complete_task(task.id)
    assert format_entry(task) == "× courses"


def test_format_event_with_and_without_time(journal: Journal) -> None:
    """Un événement affiche sa date, et son heure si elle existe."""
    with_time = journal.add_event("dentiste", "2026-11-10", "14:30")
    without = journal.add_event("fête", "2026-12-24")
    assert format_entry(with_time) == "○ dentiste (2026-11-10 14:30)"
    assert format_entry(without) == "○ fête (2026-12-24)"


def test_format_note(journal: Journal) -> None:
    """Une note s'affiche avec son tiret."""
    assert format_entry(journal.add_note("idée")) == "– idée"


def test_options(journal: Journal) -> None:
    """Les options ajoutent la description et l'identifiant."""
    task = journal.add_task("courses", "pain")
    text = format_entry(task, show_id=True, show_description=True)
    assert text == f"• courses : pain [{task.id}]"


def test_description_hidden_when_empty(journal: Journal) -> None:
    """Sans description, rien n'est ajouté même si on la demande."""
    task = journal.add_task("courses")
    assert format_entry(task, show_description=True) == "• courses"


def test_format_entries(journal: Journal) -> None:
    """Plusieurs entrées s'affichent une par ligne."""
    journal.add_task("a")
    journal.add_note("b")
    assert format_entries(journal.get_entries()) == "• a\n– b"


def test_format_entries_empty() -> None:
    """Une liste vide donne un message explicite."""
    assert format_entries([]) == "(aucune entrée)"
