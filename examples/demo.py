"""Petit scénario d'utilisation de la bibliothèque.

Lancer depuis la racine du projet : ``python examples/demo.py``.
Le script produit les fichiers ``logs/debug.log`` et ``logs/error.log``.
"""

import sys
from pathlib import Path

# Permet de lancer le script sans installer le package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bujo import (  # noqa: E402
    BujoError,
    Journal,
    format_entries,
    setup_logging,
    teardown_logging,
)


def main() -> None:
    """Déroule un scénario complet, y compris des erreurs volontaires."""
    setup_logging("logs")
    journal = Journal()

    courses = journal.add_task("Faire les courses", "Pain, lait, café")
    rapport = journal.add_task("Écrire le rapport", "Partie 2")
    vieux = journal.add_task("Ranger le bureau")
    journal.add_event("Rendez-vous dentiste", "2026-12-10", "14:30")
    journal.add_note("Idée : tester l'export Markdown")

    journal.complete_task(courses.id)
    journal.abandon_task(vieux.id)
    journal.migrate_task(rapport.id, _tomorrow())

    print("Tâches en cours :")
    print(format_entries(journal.pending_tasks()))
    print("\nToutes les entrées :")
    print(format_entries(journal.get_entries()))

    # Erreurs volontaires pour alimenter error.log.
    for action in (
        lambda: journal.complete_task(vieux.id),  # tâche abandonnée
        lambda: journal.complete_task("id-inexistant"),
        lambda: journal.add_task("   "),
    ):
        try:
            action()
        except BujoError as error:
            print(f"Erreur attendue : {error}")

    teardown_logging()


def _tomorrow() -> str:
    """Retourne la date de demain au format ISO."""
    from datetime import date, timedelta

    return (date.today() + timedelta(days=1)).isoformat()


if __name__ == "__main__":
    main()
