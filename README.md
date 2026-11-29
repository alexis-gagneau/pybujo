# bujo

Une bibliothèque Python de **Bullet Journal** — *votre carnet BuJo, en code* :
tâches, événements et notes, cycle de vie, signifiants, Daily / Monthly Logs,
migration, Future Log, collections, recherche, sauvegarde JSON et export
Markdown.

> Projet réalisé dans le cadre du cours de développement Python (CY Tech).
> **Équipe :** Victor Ji & Alexis Gagneau

## Ce que fait la bibliothèque

### ✅ Socle (niveau 1)

- Trois types d'entrées : **tâches**, **événements** (date, heure optionnelle)
  et **notes**, avec un **identifiant unique** chacune.
- Cycle de vie d'une tâche : à faire `•` → terminée `×`, migrée `>`,
  planifiée `<` ou abandonnée `~` — quatre états définitifs, toute nouvelle
  transition est refusée par une exception.

### ✅ Méthode Bullet Journal (niveau 2)

- **Daily Log** (page du jour) et **Monthly Log** (tâches du mois + calendrier
  des événements, trié par date et heure).
- **Migration en lot** : fin de journée (`migrate_pending`) et fin de mois
  (`migrate_month`), décembre compris. Une migration ne change jamais l'état
  du journal si une date est invalide.
- **Signifiants** priorité `*` et idée `!`, devant le symbole, sur tous les
  types d'entrées — ils suivent la tâche quand elle est migrée.
- Affichage texte façon rapid logging (symboles papier).

### ✅ Aller plus loin (niveau 3)

- **Future Log** : `plan_task()` note directement une tâche sur un mois à
  venir (refuse le passé) ; `future_log()` regroupe les mois à venir.
- **Collections** : listes thématiques d'entrées (lecture, projet, courses…),
  créées, remplies et supprimées via le journal.
- **Sauvegarde / rechargement JSON**, en écriture atomique : le journal
  rechargé est immédiatement fonctionnel.
- **Export Markdown** : Daily Log, Monthly Log et collection.
- **Recherche** : par type, signifiant, état, période, mot-clé ou collection,
  filtres combinables, insensible à la casse.
- **Index** jour / mois / collections, maintenu à chaque opération.

## Structure du projet

```
bujo/
  entries.py         # Entry (abstraite), Task, Event, Note, TaskState
  journal.py         # Journal : actions, index, migrations, Future Log, recherche
  logs.py            # DailyLog, MonthlyLog, FutureLog (vues)
  collection.py      # Collection (liste thématique d'entrées)
  index.py           # DayIndex, MonthIndex, CollectionIndex, JournalIndex
  search.py          # recherche multi-critères
  storage.py         # sauvegarde / rechargement JSON
  export.py          # export Markdown (logs, collections)
  fileio.py          # écriture atomique de fichiers
  signifiers.py      # Signifier (priorité, idée)
  exceptions.py      # exceptions personnalisées
  validators.py      # validation des noms, dates, heures
  display.py         # mise en forme texte (entrées, logs, collections, index)
  logging_config.py  # fichiers de logs (debug.log, error.log)
tests/               # tests pytest
docs/                # documentation Sphinx
examples/demo.py     # scénario d'utilisation complet
logs/                # fichiers de logs produits par la démo
.github/workflows/   # pipeline CI
```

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

La bibliothèque n'a **aucune dépendance externe** ; `requirements.txt` ne
contient que les outils de développement (pytest, flake8, interrogate,
sphinx).

## Utilisation

```python
from bujo import Journal, format_entries, setup_logging

setup_logging("logs")            # optionnel : active les fichiers de logs
journal = Journal()

courses = journal.add_task("Faire les courses", "Pain, lait")
rapport = journal.add_task("Écrire le rapport", signifiers=["priority"])
journal.add_event("Dentiste", "2026-12-10", "14:30")
journal.add_note("Idée : export Markdown", signifiers=["idea"])

journal.complete_task(courses.id)                 # × terminée
nouvelle = journal.migrate_task(rapport.id, "2026-12-05")  # > migrée

print(format_entries(journal.pending_tasks()))    # tâches en cours
journal.delete_entry(nouvelle.id)                 # suppression
```

### Daily Log, Monthly Log et migration

```python
from bujo import format_daily_log, format_monthly_log

print(format_daily_log(journal.daily_log()))
# == Lundi 23 novembre 2026 ==
# × Faire les courses
# * • Écrire le rapport
# ○ Dentiste (2026-12-10 14:30)
# ! – Idée : export Markdown

print(format_monthly_log(journal.monthly_log(2026, 11)))

journal.migrate_pending("2026-11-23", "2026-11-24")   # fin de journée
journal.migrate_month(2026, 11)                       # fin de mois
```

### Future Log, collections et recherche

```python
from bujo import format_future_log

journal.plan_task("Préparer les exams", "2027-01-04")   # note directe au futur
print(format_future_log(journal.future_log(3)))         # 3 mois à venir

journal.create_collection("Lecture", "Livres à lire")
note = journal.add_note("Le Guide du Zazeu")
journal.add_to_collection(note.id, "Lecture")

resultats = journal.search(kinds="note", keyword="guide")
resultats = journal.search(signifiers="priority", start="2026-12-01")
```

### Sauvegarde JSON et export Markdown

```python
from bujo import save_journal, load_journal
from bujo.export import daily_log_to_markdown, save_markdown

save_journal(journal, "journal.json")            # rechargé par load_journal
save_markdown(daily_log_to_markdown(journal.daily_log()), "journal.md")
```

Un exemple complet est dans `examples/demo.py` (`python examples/demo.py`).

### API principale (`Journal`)

| Méthode | Rôle |
|---------|------|
| `add_task(name, description="", log_date=None, signifiers=(), collection=None)` | ajoute une tâche (log du jour par défaut) |
| `add_event(name, event_date, event_time=None, ...)` / `add_note(name, ...)` | ajoute un événement / une note |
| `complete_task(id)` / `abandon_task(id)` | termine / abandonne une tâche |
| `migrate_task(id, date)` / `schedule_task(id, date)` | migre / planifie une tâche existante (crée la nouvelle) |
| `plan_task(name, target_date, ...)` | note une tâche directement dans le Future Log |
| `future_log(months=6)` | vue des mois à venir |
| `migrate_pending(from_day, to_day)` / `migrate_month(year, month)` | migration en lot |
| `delete_entry(id)` | supprime une entrée |
| `daily_log(day=None)` / `monthly_log(year=None, month=None)` | vues par jour / par mois |
| `create_collection(name, description="")` / `delete_collection(name)` | collections |
| `add_to_collection(entry_id, name)` / `remove_from_collection(entry_id)` | gère les membres |
| `collection_entries(name)` / `get_collection(name)` / `collections()` | consultation |
| `search(kinds=..., signifiers=..., states=..., start=..., end=..., keyword=..., collection=...)` | recherche multi-critères |
| `index()` | index jour / mois / collections |
| `add_signifier(id, sig)` / `remove_signifier(id, sig)` | priorité (`*`) ou idée (`!`) |
| `pending_tasks(log_date=None)`, `get_entries(log_date=None)`, `get_entry(id)` | consultation |

Toutes les erreurs héritent de `BujoError` : `EmptyNameError`,
`EntryNotFoundError`, `InvalidDateError`, `InvalidEntryTypeError`,
`InvalidSignifierError`, `InvalidStateTransitionError`,
`CollectionNotFoundError`, `DuplicateCollectionError`,
`DuplicateEntryError`, `InvalidSearchError`, `InvalidFileFormatError`,
`StorageError`.

## Qualité et tests

```bash
pytest --cov                  # tests + couverture (100 %)
flake8 .                      # PEP 8
interrogate -v .              # présence des docstrings
sphinx-build -b html docs docs/_build/html   # documentation
```

La CI GitHub Actions (`.github/workflows/ci.yml`) lance ces trois
vérifications à chaque push.

## Logs

`setup_logging("logs")` crée `logs/debug.log` (tous les messages) et
`logs/error.log` (ERROR et CRITICAL uniquement). Les fichiers du dépôt ont
été produits par `examples/demo.py`.

## Choix de conception

Voir `docs/design.rst` (identifiant unique, table de transitions,
opérations atomiques, vues instantanées, date du jour injectable,
sauvegarde JSON...).

## Déploiement (PyPI)

Le pipeline `.github/workflows/publish.yml` se déclenche sur un tag de
version (`v1.0.0`, `v1.0.1`...) : tests complets, build sdist + wheel,
`twine check`, test de fumée du wheel installé dans un environnement
vierge, puis publication sur **TestPyPI** d'abord et sur **PyPI** ensuite
(seulement pour une version stable `X.Y.Z`, jamais pour une préversion).

La publication lit deux secrets GitHub (*Settings → Secrets and variables
→ Actions*), jamais le dépôt :

| Secret | Contenu | Généré sur |
|---|---|---|
| `TEST_PYPI_API_TOKEN` | jeton d'API | test.pypi.org |
| `PYPI_API_TOKEN` | jeton d'API | pypi.org |

Tant qu'un secret est absent, le pipeline s'exécute entièrement (build,
tests, test de fumée) et saute seulement l'étape de publication.

Déclencher une release :

```bash
git tag v1.0.0 && git push origin v1.0.0
```

## License

[MIT](LICENSE)
