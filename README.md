# bujo : une bibliothèque Python de Bullet Journal

Bibliothèque Python pour gérer les entrées d'un Bullet Journal
(tâches, événements, notes) et le cycle de vie des tâches.
Projet réalisé dans le cadre du cours de développement Python.

**Équipe :** _Victor Ji et Alexis Gagneau_

## État d'avancement

| Niveau | Contenu | État |
|--------|---------|------|
| 1 | Socle : tâches, événements, notes, cycle de vie, exceptions, logs, tests, CI, docs | fait |
| 2 | Daily / Monthly Logs, migration en lot, signifiants, affichage par log | à faire |
| 3 | Future Log, collections, JSON, Markdown, recherche | à faire |

## Installation

Avec Anaconda :

```bash
conda env create -f environment.yml
conda activate bujo
```

Ou avec `pip` :

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

La bibliothèque n'a **aucune dépendance externe** ; `requirements.txt`
ne contient que les outils de développement (pytest, flake8, interrogate,
sphinx).

## Utilisation

```python
from bujo import Journal, format_entries, setup_logging

setup_logging("logs")            # optionnel : active les fichiers de logs
journal = Journal()

courses = journal.add_task("Faire les courses", "Pain, lait")
rapport = journal.add_task("Écrire le rapport")
journal.add_event("Dentiste", "2026-12-10", "14:30")
journal.add_note("Idée : export Markdown")

journal.complete_task(courses.id)                 # × terminée
nouvelle = journal.migrate_task(rapport.id, "2026-11-03")  # > migrée

print(format_entries(journal.pending_tasks()))    # tâches en cours
journal.delete_entry(nouvelle.id)                 # suppression
```

Un exemple complet est dans `examples/demo.py`
(`python examples/demo.py`).

### API principale (`Journal`)

| Méthode | Rôle |
|---------|------|
| `add_task(name, description="", log_date=None)` | ajoute une tâche (log du jour par défaut) |
| `add_event(name, event_date, event_time=None, ...)` | ajoute un événement |
| `add_note(name, description="", ...)` | ajoute une note |
| `complete_task(id)` / `abandon_task(id)` | termine / abandonne une tâche |
| `migrate_task(id, date)` / `schedule_task(id, date)` | migre / planifie (crée la nouvelle tâche) |
| `delete_entry(id)` | supprime une entrée |
| `pending_tasks(log_date=None)` | liste les tâches en cours |
| `get_entries(log_date=None)`, `get_entry(id)` | consultation |

Les erreurs héritent toutes de `BujoError` (`EmptyNameError`,
`EntryNotFoundError`, `InvalidDateError`, `InvalidEntryTypeError`,
`InvalidStateTransitionError`).

## Cycle de vie d'une tâche

Une tâche « à faire » (`•`) peut devenir terminée (`×`), migrée (`>`),
planifiée (`<`) ou abandonnée (`~`). Ces quatre états sont définitifs.

## Structure du projet

```
bujo/
  entries.py         # Entry (abstraite), Task, Event, Note, TaskState
  journal.py         # Journal : actions de l'utilisateur
  exceptions.py      # exceptions personnalisées
  validators.py      # validation des noms, dates, heures
  display.py         # mise en forme texte (symboles du rapid logging)
  logging_config.py  # fichiers de logs (debug.log, error.log)
tests/               # tests pytest
docs/                # documentation Sphinx
examples/demo.py     # scénario d'utilisation
logs/                # fichiers de logs produits par la démo
.github/workflows/   # pipeline CI
```

## Qualité et tests

```bash
pytest --cov                  # tests + couverture (visé : > 90 %)
flake8 .                      # PEP 8
interrogate -v .              # présence des docstrings
sphinx-build -b html docs docs/_build/html   # documentation
```

La CI GitHub Actions (`.github/workflows/ci.yml`) lance ces trois
vérifications à chaque push.

## Logs

`setup_logging("logs")` crée `logs/debug.log` (tous les messages) et
`logs/error.log` (ERROR et CRITICAL uniquement). Les fichiers du dépôt
ont été produits par `examples/demo.py`.

## Choix de conception

Voir `docs/design.rst` (identifiant unique, table de transitions,
opérations atomiques, date du jour injectable...).
