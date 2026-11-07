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
