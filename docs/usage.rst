Utilisation
===========

Premiers pas
------------

.. code-block:: python

   from bujo import Journal, format_entries

   journal = Journal()
   task = journal.add_task("Faire les courses", "Pain, lait")
   journal.add_event("Dentiste", "2026-12-10", "14:30")
   journal.add_note("Idée de projet")

   journal.complete_task(task.id)
   print(format_entries(journal.get_entries()))

Cycle de vie d'une tâche
------------------------

Une tâche est créée à l'état *à faire*. Depuis cet état (et seulement
celui-ci) elle peut devenir *terminée*, *migrée*, *planifiée* ou
*abandonnée*. Ces quatre états sont définitifs.

.. list-table::
   :header-rows: 1

   * - Symbole
     - État
     - Méthode du journal
   * - ``•``
     - à faire
     - ``add_task``
   * - ``×``
     - terminée
     - ``complete_task``
   * - ``>``
     - migrée
     - ``migrate_task``
   * - ``<``
     - planifiée
     - ``schedule_task``
   * - ``~``
     - abandonnée
     - ``abandon_task``

Migrer ou planifier une tâche crée une **nouvelle** tâche « à faire »
à la date de destination ; la fonction retourne cette nouvelle tâche.

Signifiants
-----------

Un signifiant se place devant le symbole : ``*`` pour une priorité, ``!``
pour une idée. Il fonctionne sur tous les types d'entrées et suit la
tâche lorsqu'elle est migrée.

.. code-block:: python

   task = journal.add_task("Rendre le rapport", signifiers=["priority"])
   journal.add_signifier(task.id, "!")        # ajout après coup
   journal.remove_signifier(task.id, "!")

On peut donner l'objet :class:`bujo.signifiers.Signifier`, son symbole
(``"*"``) ou son nom (``"priority"``, ``"idée"``).

Daily Logs et Monthly Logs
--------------------------

.. code-block:: python

   from bujo import format_daily_log, format_monthly_log

   print(format_daily_log(journal.daily_log("2026-11-02")))
   print(format_monthly_log(journal.monthly_log(2026, 11)))

Résultat :

.. code-block:: text

   == Lundi 2 novembre 2026 ==
   * • Rendre le rapport
   ○ Dentiste (2026-11-10 14:30)
   – Idée de projet

Le Monthly Log contient les entrées écrites pendant le mois et un
calendrier des événements qui *ont lieu* ce mois-ci (même s'ils ont été
notés un autre mois). Ces logs sont des vues instantanées : pour voir un
ajout, on redemande le log au journal.

Migration
---------

.. code-block:: python

   # fin de journée : tout ce qui n'est pas fini passe à demain
   nouvelles = journal.migrate_pending("2026-11-02", "2026-11-03")

   # fin de mois : tout passe au 1er du mois suivant
   nouvelles = journal.migrate_month(2026, 11)

Les tâches d'origine passent à l'état *migrée*, les terminées et les
abandonnées restent en place. Si les dates sont invalides (destination
non postérieure par exemple), rien n'est migré.

Future Log et planification
---------------------------

.. code-block:: python

   # noter directement une tâche dans le futur
   journal.plan_task("Déclaration d'impôts", "2027-02-10")

   # ou planifier une tâche existante (elle passe à l'état « planifiée »)
   journal.schedule_task(task.id, "2027-01-15")

   print(format_future_log(journal.future_log(6)))

Le Future Log couvre les mois **après** le mois courant. Il n'a pas de
stockage propre : il regroupe les tâches dont le log tombe dans un mois
futur et les événements dont la date tombe dans un mois futur.

Collections et index
--------------------

.. code-block:: python

   journal.create_collection("Lecture", "Livres à lire")
   journal.add_note("Dune", collection="Lecture")
   journal.add_to_collection(task.id, "lecture")   # casse ignorée

   print(format_collection(
       journal.get_collection("Lecture"),
       journal.collection_entries("Lecture"),
   ))
   print(format_index(journal.index()))

Une entrée appartient à au plus une collection. Supprimer une collection
(``delete_collection``) détache ses entrées sans les supprimer.

Recherche
---------

Tous les critères sont combinés avec un ET ; un critère omis n'est pas
appliqué. Casse et accents sont ignorés pour les mots-clés.

.. code-block:: python

   journal.search(kinds="task", states="todo", signifiers="*")
   journal.search(start="2026-11-01", end="2026-11-30", keyword="rapport")
   journal.search(collection="Lecture", kinds=["note", "event"])

Sauvegarde JSON
---------------

.. code-block:: python

   from bujo import save_journal, load_journal

   save_journal(journal, "journal.json")      # droits 600, écriture atomique
   journal = load_journal("journal.json")

Le fichier est du JSON lisible (pas de ``pickle``). Au chargement, chaque
champ est revalidé ; un fichier invalide lève
:class:`bujo.exceptions.InvalidFileFormatError` avec la position de
l'erreur (par exemple ``entries[3] : ...``).

Export Markdown
---------------

.. code-block:: python

   from bujo import daily_log_to_markdown, save_markdown

   texte = daily_log_to_markdown(journal.daily_log("2026-11-02"))
   save_markdown(texte, "exports/2026-11-02.md")

``monthly_log_to_markdown`` et ``collection_to_markdown`` fonctionnent de
la même façon. Les textes saisis sont échappés pour ne pas être
interprétés comme du Markdown ou du HTML.

Gestion des erreurs
-------------------

Toutes les erreurs de la bibliothèque héritent de
:class:`bujo.exceptions.BujoError`.

.. code-block:: python

   from bujo import BujoError

   try:
       journal.complete_task("identifiant-inconnu")
   except BujoError as error:
       print(error)

Logs
----

La bibliothèque n'écrit aucun fichier par défaut. Pour activer
``logs/debug.log`` (tout) et ``logs/error.log`` (ERROR et CRITICAL) :

.. code-block:: python

   from bujo import setup_logging

   setup_logging("logs")
