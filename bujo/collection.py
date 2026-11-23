"""Collections : les pages thématiques libres du Bullet Journal.

Une collection regroupe des entrées autour d'un thème (liste de lecture,
projet, courses...). Une entrée appartient à **au plus une** collection :
c'est plus simple à expliquer et à sauvegarder, et ça suffit pour le
besoin décrit dans le sujet. Le lien se fait par le *nom* de la
collection, stocké dans l'entrée.
"""

from __future__ import annotations

from datetime import datetime

from bujo.validators import clean_name


class Collection:
    """Une collection nommée, avec une description facultative."""

    def __init__(
        self,
        name: str,
        description: str = "",
        *,
        created_at: datetime | None = None,
    ) -> None:
        """Crée une collection.

        :param name: nom de la collection (non vide).
        :param description: description libre.
        :param created_at: date de création imposée (rechargement).
        :raises EmptyNameError: si le nom est vide.
        """
        self._name = clean_name(name)
        self._description = (description or "").strip()
        self._created_at = created_at or datetime.now()

    @property
    def name(self) -> str:
        """Nom de la collection (non modifiable)."""
        # Le nom sert de lien depuis les entrées : le laisser modifiable
        # obligerait à mettre à jour toutes les entrées rattachées.
        return self._name

    @property
    def key(self) -> str:
        """Nom normalisé servant de clé (la casse est ignorée)."""
        return self._name.casefold()

    @property
    def description(self) -> str:
        """Description de la collection."""
        return self._description

    @description.setter
    def description(self, value: str) -> None:
        """Modifie la description."""
        self._description = (value or "").strip()

    @property
    def created_at(self) -> datetime:
        """Date de création."""
        return self._created_at

    def __repr__(self) -> str:
        """Représentation lisible pour le débogage."""
        return f"Collection(name={self._name!r})"
