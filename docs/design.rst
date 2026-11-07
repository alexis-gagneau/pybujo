Choix de conception
===================

Identifiant unique
   Chaque entrée porte un UUID. Le nom ne peut pas servir d'identifiant :
   deux tâches peuvent avoir le même nom, et une tâche migrée réapparaît
   sous le même nom d'un jour à l'autre.

Classe abstraite ``Entry``
   Elle porte ce qui est commun (nom, description, date du log, date de
   création). Le cycle de vie n'existe que dans ``Task`` : un événement ou
   une note ne peut donc pas être « terminé » par construction.

Table de transitions
   Les règles du cycle de vie sont dans un dictionnaire
   (``_ALLOWED_TRANSITIONS``) plutôt que dans des ``if`` dispersés.

Journal en dictionnaire
   ``{identifiant: entrée}`` : accès et suppression en O(1), ordre
   d'ajout conservé.

Opérations atomiques
   Pour la migration, la validation de la date et de l'état précède
   toute modification : en cas d'erreur, le journal reste inchangé.

Date du jour injectable
   ``Journal(today_provider=...)`` permet de fixer la date dans les tests.

Logging
   La bibliothèque pose seulement un ``NullHandler``. L'application
   appelle ``setup_logging`` pour obtenir les fichiers de logs.

Pas de ``print``
   Le module ``display`` retourne des chaînes ; c'est à l'application de
   les afficher.
