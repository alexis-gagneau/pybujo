"""Tests des collections et de l'index."""

from datetime import date

import pytest

from bujo import (
    Collection,
    CollectionNotFoundError,
    DuplicateCollectionError,
    DuplicateEntryError,
    EmptyNameError,
    EntryNotFoundError,
    Journal,
    Task,
    format_collection,
    format_index,
)


class TestCollectionObject:
    """La classe Collection seule."""

    def test_basic(self) -> None:
        """Nom nettoyé, clé sans casse, description modifiable."""
        c = Collection("  Lecture ", " livres ")
        assert c.name == "Lecture"
        assert c.key == "lecture"
        assert c.description == "livres"
        c.description = "  romans "
        assert c.description == "romans"
        c.description = None  # type: ignore[assignment]
        assert c.description == ""
        assert "Lecture" in repr(c)
        assert c.created_at is not None

    def test_empty_name(self) -> None:
        """Un nom vide est refusé."""
        with pytest.raises(EmptyNameError):
            Collection("  ")


class TestJournalCollections:
    """Gestion des collections dans le journal."""

    def test_create_and_get(self, journal: Journal) -> None:
        """Création puis recherche par nom, casse ignorée."""
        created = journal.create_collection("Lecture", "À lire")
        assert journal.get_collection("lecture") is created
        assert journal.collections() == [created]

    def test_duplicate_ignores_case(self, journal: Journal) -> None:
        """Deux collections ne diffèrent pas que par la casse."""
        journal.create_collection("Lecture")
        with pytest.raises(DuplicateCollectionError):
            journal.create_collection("LECTURE")
        assert len(journal.collections()) == 1

    def test_add_collection_duplicate(self, journal: Journal) -> None:
        """add_collection refuse aussi les doublons."""
        journal.add_collection(Collection("a"))
        with pytest.raises(DuplicateCollectionError):
            journal.add_collection(Collection("A"))

    def test_unknown_collection(self, journal: Journal) -> None:
        """Une collection inconnue lève CollectionNotFoundError."""
        with pytest.raises(CollectionNotFoundError) as info:
            journal.get_collection("rien")
        assert info.value.name == "rien"

    def test_add_with_collection(self, journal: Journal) -> None:
        """Les trois add_* acceptent une collection existante."""
        journal.create_collection("Projet")
        task = journal.add_task("a", collection="projet")
        event = journal.add_event("b", "2026-12-01", collection="PROJET")
        note = journal.add_note("c", collection="Projet")
        # Le nom enregistré est toujours le vrai nom de la collection.
        assert {e.collection for e in (task, event, note)} == {"Projet"}
        assert journal.collection_entries("Projet") == [task, event, note]

    def test_add_with_unknown_collection(self, journal: Journal) -> None:
        """Une collection inconnue empêche la création de l'entrée."""
        with pytest.raises(CollectionNotFoundError):
            journal.add_task("a", collection="rien")
        assert len(journal) == 0

    def test_add_and_remove_from_collection(self, journal: Journal) -> None:
        """Rattacher puis détacher une entrée existante."""
        journal.create_collection("A")
        journal.create_collection("B")
        task = journal.add_task("x")
        journal.add_to_collection(task.id, "a")
        assert task.collection == "A"
        journal.add_to_collection(task.id, "B")  # elle quitte A
        assert journal.collection_entries("A") == []
        assert journal.collection_entries("B") == [task]
        journal.remove_from_collection(task.id)
        assert task.collection is None

    def test_collection_errors(self, journal: Journal) -> None:
        """Entrée ou collection inconnue : erreurs claires."""
        journal.create_collection("A")
        task = journal.add_task("x")
        with pytest.raises(EntryNotFoundError):
            journal.add_to_collection("inconnu", "A")
        with pytest.raises(CollectionNotFoundError):
            journal.add_to_collection(task.id, "rien")
        with pytest.raises(EntryNotFoundError):
            journal.remove_from_collection("inconnu")
        with pytest.raises(CollectionNotFoundError):
            journal.collection_entries("rien")

    def test_delete_collection_keeps_entries(self, journal: Journal) -> None:
        """Supprimer une collection détache ses entrées sans les perdre."""
        journal.create_collection("A")
        task = journal.add_task("x", collection="A")
        assert journal.delete_collection("a") == 1
        assert task.collection is None
        assert len(journal) == 1
        with pytest.raises(CollectionNotFoundError):
            journal.get_collection("A")
        journal.create_collection("A")  # le nom est de nouveau libre

    def test_delete_unknown_collection(self, journal: Journal) -> None:
        """Supprimer une collection inconnue échoue."""
        with pytest.raises(CollectionNotFoundError):
            journal.delete_collection("rien")

    def test_migration_keeps_collection(self, journal: Journal) -> None:
        """Une tâche migrée reste dans sa collection."""
        journal.create_collection("Projet")
        task = journal.add_task("x", collection="Projet")
        new = journal.migrate_task(task.id, "2026-11-03")
        assert new.collection == "Projet"

    def test_entry_collection_validation(self) -> None:
        """Le nom de collection d'une entrée ne peut pas être vide."""
        task = Task("x", "2026-11-02", collection=" A ")
        assert task.collection == "A"
        with pytest.raises(EmptyNameError):
            task.collection = "  "
        task.collection = None
        assert task.collection is None


class TestAddEntry:
    """Ajout d'une entrée déjà construite."""

    def test_add_entry(self, journal: Journal) -> None:
        """L'entrée est rangée et indexée par jour."""
        task = Task("x", "2026-11-05", entry_id="fixe")
        journal.add_entry(task)
        assert journal.get_entry("fixe") is task
        assert journal.daily_log("2026-11-05").entries == [task]

    def test_duplicate_id(self, journal: Journal) -> None:
        """Un identifiant déjà pris est refusé."""
        journal.add_entry(Task("a", "2026-11-05", entry_id="x"))
        with pytest.raises(DuplicateEntryError) as info:
            journal.add_entry(Task("b", "2026-11-05", entry_id="x"))
        assert info.value.entry_id == "x"
        assert len(journal) == 1

    def test_unknown_collection(self, journal: Journal) -> None:
        """Une collection inconnue est refusée."""
        with pytest.raises(CollectionNotFoundError):
            journal.add_entry(Task("a", "2026-11-05", collection="rien"))

    def test_collection_case_is_aligned(self, journal: Journal) -> None:
        """La casse de la collection est alignée sur la vraie."""
        journal.create_collection("Lecture")
        task = Task("a", "2026-11-05", collection="lecture")
        journal.add_entry(task)
        assert task.collection == "Lecture"


class TestIndex:
    """L'index du journal."""

    def test_empty_index(self, journal: Journal) -> None:
        """Un journal vide a un index vide."""
        index = journal.index()
        assert index.months == ()
        assert index.collections == ()
        assert "(aucun log)" in format_index(index)
        assert "(aucune collection)" in format_index(index)

    def test_months_days_and_counts(self, journal: Journal) -> None:
        """Mois et jours sont triés, avec leur nombre d'entrées."""
        journal.add_task("a", log_date="2026-12-01")
        journal.add_task("b", log_date="2026-11-05")
        journal.add_note("c", log_date="2026-11-05")
        journal.add_task("d", log_date="2026-11-02")
        index = journal.index()
        assert [(m.year, m.month, m.count) for m in index.months] == [
            (2026, 11, 3),
            (2026, 12, 1),
        ]
        november = index.months[0]
        assert [(d.day, d.count) for d in november.days] == [
            (date(2026, 11, 2), 1),
            (date(2026, 11, 5), 2),
        ]

    def test_collections_with_counts(self, journal: Journal) -> None:
        """Les collections sont triées et comptent leurs entrées."""
        journal.create_collection("Zèbre", "animaux")
        journal.create_collection("Lecture")
        journal.add_task("a", collection="Lecture")
        journal.add_note("b", collection="lecture")
        items = journal.index().collections
        assert [(c.name, c.count) for c in items] == [
            ("Lecture", 2),
            ("Zèbre", 0),
        ]
        assert items[1].description == "animaux"

    def test_format_index(self, journal: Journal) -> None:
        """Mise en forme texte de l'index."""
        journal.create_collection("Lecture")
        journal.add_task("a", collection="Lecture")
        journal.add_task("b", log_date="2026-11-05")
        assert format_index(journal.index()) == (
            "== Index ==\n"
            "Logs\n"
            "  Novembre 2026 (2)\n"
            "    2026-11-02 (1)\n"
            "    2026-11-05 (1)\n"
            "Collections\n"
            "  Lecture (1)"
        )

    def test_format_collection(self, journal: Journal) -> None:
        """Mise en forme d'une collection."""
        collection = journal.create_collection("Lecture")
        journal.add_note("Dune", collection="Lecture")
        text = format_collection(
            collection, journal.collection_entries("Lecture")
        )
        assert text == "== Lecture ==\n– Dune"

    def test_format_empty_collection(self, journal: Journal) -> None:
        """Une collection vide est affichée proprement."""
        collection = journal.create_collection("Vide")
        assert format_collection(collection, []) == (
            "== Vide ==\n(aucune entrée)"
        )

    def test_delete_keeps_index_in_sync(self, journal: Journal) -> None:
        """Supprimer la dernière entrée d'un jour le retire de l'index."""
        task = journal.add_task("a")
        journal.delete_entry(task.id)
        assert journal.index().months == ()
