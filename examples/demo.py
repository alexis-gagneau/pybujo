"""Petit scénario d'utilisation de la bibliothèque (niveaux 1 à 3).

Lancer depuis la racine du projet : ``python examples/demo.py``.
Le script produit les fichiers ``logs/debug.log`` et ``logs/error.log``.
La sauvegarde JSON et l'export Markdown sont écrits dans un dossier
temporaire, supprimé à la fin (un journal est une donnée privée : on ne
laisse pas de copie traîner dans le dépôt).
"""

import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

# Permet de lancer le script sans installer le package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bujo import (  # noqa: E402
    BujoError,
    Journal,
    collection_to_markdown,
    daily_log_to_markdown,
    format_collection,
    format_daily_log,
    format_entries,
    format_future_log,
    format_index,
    format_monthly_log,
    load_journal,
    save_journal,
    save_markdown,
    setup_logging,
    teardown_logging,
)


def main() -> None:
    """Déroule un scénario complet, y compris des erreurs volontaires."""
    setup_logging("logs")
    journal = Journal()
    today = date.today()
    tomorrow = today + timedelta(days=1)

    # --- Niveau 1 et 2 : une journée de travail --------------------
    journal.create_collection("Lecture", "Livres à lire")
    courses = journal.add_task("Faire les courses", "Pain, lait, café")
    rapport = journal.add_task(
        "Écrire le rapport", "Partie 2", signifiers=["priority"]
    )
    bureau = journal.add_task("Ranger le bureau")
    journal.add_event("Rendez-vous dentiste", today, "14:30")
    journal.add_note("Tester l'export Markdown", signifiers=["idea"])
    journal.add_note("Dune, de Frank Herbert", collection="Lecture")

    journal.complete_task(courses.id)
    journal.abandon_task(bureau.id)
    print(format_daily_log(journal.daily_log()))

    migrated = journal.migrate_pending(today, tomorrow)
    print(f"\n{len(migrated)} tâche(s) migrée(s) vers demain.")

    # --- Niveau 3 : Future Log, collections, index -----------------
    journal.plan_task("Déclaration d'impôts", today + timedelta(days=60))
    journal.plan_task(
        "Préparer les vacances",
        today + timedelta(days=90),
        signifiers=["!"],
    )
    print("\n" + format_future_log(journal.future_log(3)))
    print("\n" + format_collection(
        journal.get_collection("Lecture"),
        journal.collection_entries("Lecture"),
    ))
    print("\n" + format_index(journal.index()))

    # --- Niveau 3 : recherche ----------------------------------------
    print("\nRecherche : tâches en cours contenant « rapport » :")
    print(format_entries(journal.search(states="todo", keyword="rapport")))
    print("\nRecherche : entrées avec un signifiant « idée » :")
    print(format_entries(journal.search(signifiers="idea")))

    # --- Niveau 3 : sauvegarde JSON et export Markdown ---------------
    with tempfile.TemporaryDirectory() as folder:
        path = save_journal(journal, Path(folder) / "journal.json")
        reloaded = load_journal(path)
        print(f"\nSauvegarde puis rechargement : {len(reloaded)} entrées.")

        markdown = daily_log_to_markdown(journal.daily_log(tomorrow))
        save_markdown(markdown, Path(folder) / "demain.md")
        print("\nExport Markdown du Daily Log de demain :")
        print(markdown)
        print(collection_to_markdown(
            journal.get_collection("Lecture"),
            journal.collection_entries("Lecture"),
        ))

    print(format_monthly_log(journal.monthly_log()))
    journal.migrate_month(today.year, today.month)

    # --- Erreurs volontaires pour alimenter error.log ----------------
    for action in (
        lambda: journal.complete_task(bureau.id),  # tâche abandonnée
        lambda: journal.complete_task("id-inexistant"),
        lambda: journal.add_task("   "),
        lambda: journal.migrate_pending(tomorrow, today),  # vers le passé
        lambda: journal.add_signifier(rapport.id, "urgent"),
        lambda: journal.plan_task("Passé", today - timedelta(days=1)),
        lambda: journal.add_task("x", collection="Inconnue"),
        lambda: load_journal("fichier-absent.json"),
    ):
        try:
            action()
        except BujoError as error:
            print(f"Erreur attendue : {error}")

    teardown_logging()


if __name__ == "__main__":
    main()
