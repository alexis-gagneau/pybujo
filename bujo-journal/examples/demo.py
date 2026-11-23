"""Petit scénario d'utilisation de la bibliothèque.

Lancer depuis la racine du projet : ``python examples/demo.py``.
Le script produit les fichiers ``logs/debug.log`` et ``logs/error.log``.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

# Permet de lancer le script sans installer le package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bujo import (  # noqa: E402
    BujoError,
    Journal,
    format_daily_log,
    format_monthly_log,
    setup_logging,
    teardown_logging,
)


def main() -> None:
    """Déroule un scénario complet, y compris des erreurs volontaires."""
    setup_logging("logs")
    journal = Journal()
    today = date.today()
    tomorrow = today + timedelta(days=1)

    # --- Une journée de travail ------------------------------------
    courses = journal.add_task("Faire les courses", "Pain, lait, café")
    rapport = journal.add_task(
        "Écrire le rapport", "Partie 2", signifiers=["priority"]
    )
    bureau = journal.add_task("Ranger le bureau")
    journal.add_event("Rendez-vous dentiste", today, "14:30")
    journal.add_note("Tester l'export Markdown", signifiers=["idea"])

    journal.complete_task(courses.id)
    journal.abandon_task(bureau.id)

    print("Daily Log du jour :")
    print(format_daily_log(journal.daily_log()))

    # --- Fin de journée : on migre ce qui n'est pas fini -----------
    migrated = journal.migrate_pending(today, tomorrow)
    print(f"\n{len(migrated)} tâche(s) migrée(s) vers demain :")
    print(format_daily_log(journal.daily_log(tomorrow)))
    print(f"(le rapport d'origine est maintenant : {rapport.state.value})")

    # --- Vue du mois puis migration de fin de mois ------------------
    print("\nMonthly Log :")
    print(format_monthly_log(journal.monthly_log()))
    moved = journal.migrate_month(today.year, today.month)
    print(f"\nMigration de fin de mois : {len(moved)} tâche(s) reportée(s).")

    # --- Erreurs volontaires pour alimenter error.log ----------------
    for action in (
        lambda: journal.complete_task(bureau.id),  # tâche abandonnée
        lambda: journal.complete_task("id-inexistant"),
        lambda: journal.add_task("   "),
        lambda: journal.migrate_pending(tomorrow, today),  # vers le passé
        lambda: journal.add_signifier(rapport.id, "urgent"),
    ):
        try:
            action()
        except BujoError as error:
            print(f"Erreur attendue : {error}")

    teardown_logging()


if __name__ == "__main__":
    main()
