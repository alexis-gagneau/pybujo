"""Tests de la mise en forme texte."""

from bujo import (
    Journal,
    format_daily_log,
    format_entries,
    format_entry,
    format_monthly_log,
)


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


def test_priority_prefix(journal: Journal) -> None:
    """Le signifiant s'affiche devant le symbole."""
    task = journal.add_task("rapport", signifiers=["*"])
    assert format_entry(task) == "* • rapport"


def test_signifier_order_is_stable(journal: Journal) -> None:
    """"*" passe toujours avant "!", quel que soit l'ordre d'ajout."""
    note = journal.add_note("idée", signifiers=["!", "*"])
    assert format_entry(note) == "*! – idée"


def test_signifier_with_state(journal: Journal) -> None:
    """Le signifiant et le symbole d'état se combinent."""
    task = journal.add_task("rapport", signifiers=["!"])
    journal.complete_task(task.id)
    assert format_entry(task) == "! × rapport"


def test_format_daily_log(journal: Journal) -> None:
    """Un Daily Log a un titre en français et les symboles."""
    journal.add_task("rapport", signifiers=["*"])
    journal.add_event("dentiste", "2026-11-10", "14:30")
    journal.add_note("idée")
    text = format_daily_log(journal.daily_log())
    assert text == (
        "== Lundi 2 novembre 2026 ==\n"
        "* • rapport\n"
        "○ dentiste (2026-11-10 14:30)\n"
        "– idée"
    )


def test_format_empty_daily_log(journal: Journal) -> None:
    """Un jour vide est affiché proprement."""
    text = format_daily_log(journal.daily_log("2026-08-15"))
    assert text == "== Samedi 15 août 2026 ==\n(aucune entrée)"


def test_daily_log_options(journal: Journal) -> None:
    """Les options id et description sont transmises."""
    task = journal.add_task("a", "détail")
    text = format_daily_log(
        journal.daily_log(), show_id=True, show_description=True
    )
    assert f"• a : détail [{task.id}]" in text


def test_format_monthly_log(journal: Journal) -> None:
    """Un Monthly Log affiche calendrier puis tâches."""
    journal.add_event("dentiste", "2026-11-10", "14:30")
    journal.add_event("fête", "2026-11-21")
    journal.add_task("rapport", signifiers=["*"])
    text = format_monthly_log(journal.monthly_log())
    assert text == (
        "== Novembre 2026 ==\n"
        "Calendrier\n"
        " 10 mar. ○ dentiste (14:30)\n"
        " 21 sam. ○ fête\n"
        "Tâches\n"
        "* • rapport"
    )


def test_format_empty_monthly_log(journal: Journal) -> None:
    """Un mois vide a des messages explicites."""
    text = format_monthly_log(journal.monthly_log(2027, 1))
    assert text == (
        "== Janvier 2027 ==\n"
        "Calendrier\n"
        "(aucun événement)\n"
        "Tâches\n"
        "(aucune entrée)"
    )


def test_monthly_log_options(journal: Journal) -> None:
    """Les options sont transmises à la liste des tâches."""
    task = journal.add_task("a", "détail")
    text = format_monthly_log(
        journal.monthly_log(), show_id=True, show_description=True
    )
    assert f"• a : détail [{task.id}]" in text
