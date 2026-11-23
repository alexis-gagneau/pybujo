Référence de l'API
==================

Journal
-------

.. autoclass:: bujo.journal.Journal
   :members:

Daily et Monthly Logs
---------------------

.. autoclass:: bujo.logs.DailyLog
   :members:

.. autoclass:: bujo.logs.MonthlyLog
   :members:

.. autofunction:: bujo.logs.month_start

.. autofunction:: bujo.logs.next_month

Signifiants
-----------

.. autoclass:: bujo.signifiers.Signifier
   :members:
   :undoc-members:

.. autofunction:: bujo.signifiers.to_signifier

.. autoclass:: bujo.logs.FutureLog
   :members:

Collections et index
--------------------

.. autoclass:: bujo.collection.Collection
   :members:

.. automodule:: bujo.index
   :members:

Recherche
---------

.. autofunction:: bujo.search.search_entries

.. autofunction:: bujo.search.normalize_text

Sauvegarde et export
--------------------

.. automodule:: bujo.storage
   :members: save_journal, load_journal, journal_to_dict, journal_from_dict

.. automodule:: bujo.export
   :members:

.. automodule:: bujo.fileio
   :members:

Entrées
-------

.. autoclass:: bujo.entries.Entry
   :members:

.. autoclass:: bujo.entries.Task
   :members:

.. autoclass:: bujo.entries.Event
   :members:

.. autoclass:: bujo.entries.Note
   :members:

.. autoclass:: bujo.entries.TaskState
   :members:
   :undoc-members:

Exceptions
----------

.. automodule:: bujo.exceptions
   :members:
   :show-inheritance:

Affichage
---------

.. automodule:: bujo.display
   :members:

Logs
----

.. automodule:: bujo.logging_config
   :members:

Validation
----------

.. automodule:: bujo.validators
   :members:
