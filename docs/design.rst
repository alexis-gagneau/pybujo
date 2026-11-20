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

Niveau 2
--------

Index par jour
   En plus du dictionnaire principal, le journal garde
   ``{jour: [identifiants]}``. Afficher un Daily Log n'oblige plus à
   parcourir tout le journal. Il faut le tenir à jour dans deux méthodes
   seulement (``_store`` et ``delete_entry``).

Logs = vues instantanées
   ``DailyLog`` et ``MonthlyLog`` sont construits à la demande à partir
   du journal. Stocker les entrées dans le journal *et* dans des logs
   aurait obligé à synchroniser les deux à chaque suppression ou
   migration.

Calendrier du mois
   Il se base sur la date de l'événement (``event_date``) et non sur la
   date du log : un rendez-vous noté en octobre pour novembre apparaît
   dans le calendrier de novembre.

Signifiants indépendants du type
   Ils sont portés par ``Entry`` (et non par ``Task``) et se combinent :
   une note peut être à la fois une priorité et une idée.

Migration en lot atomique
   Les dates sont validées avant de migrer la première tâche. Les
   nouvelles tâches créées pendant la boucle ne sont pas re-migrées
   (on travaille sur une liste figée).

Migration de fin de mois
   Les tâches arrivent le 1er du mois suivant ; décembre passe à janvier
   de l'année suivante.

Noms de jours et de mois écrits à la main
   Le module ``locale`` dépend de la machine ; on veut des tests
   reproductibles.
