# Changelog

Toutes les évolutions notables du projet sont notées ici.
Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et
le projet suit le [versionnage sémantique](https://semver.org/lang/fr/).

## [1.0.1] - 2026-11-30

### Corrigé
- `py.typed` manquant du wheel publié : les outils de vérification de types
  ne voyaient pas les annotations après installation. Ajout d'un contrôle du
  marqueur au test de fumée pour que cela ne se reproduise pas.

## [1.0.0] - 2026-11-29

### Ajouté
- Package construit et vérifié (sdist + wheel, test de fumée en environnement vierge).
- Pipeline de déploiement continu (GitHub Actions) déclenché par les tags
  de version `vX.Y.Z`.
- Marqueur `py.typed` : les annotations de types sont exploitables par les
  outils de vérification.

## [0.3.0] - Niveau 3

### Ajouté
- Future Log et planification (`plan_task`, `future_log`).
- Collections et index du journal.
- Sauvegarde et rechargement JSON (sans `pickle`, avec revalidation).
- Export Markdown d'un jour, d'un mois ou d'une collection.
- Recherche multi-critères (type, signifiant, état, période, mot-clé).

## [0.2.0] - Niveau 2

### Ajouté
- Daily Logs et Monthly Logs.
- Migration en lot d'un jour à l'autre et d'un mois au suivant.
- Signifiants (priorité, idée) et affichage avec les symboles du rapid
  logging.

## [0.1.0] - Niveau 1

### Ajouté
- Modèle objet : entrées (tâche, événement, note), cycle de vie des tâches.
- Exceptions personnalisées, logs (`debug.log`, `error.log`), tests, CI.
