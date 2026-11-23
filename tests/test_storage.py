"""Tests de la sauvegarde / du rechargement JSON."""

import json
import os
import stat
from datetime import date, time
from pathlib import Path
from typing import Any

import pytest

from bujo import (
    Event,
    InvalidFileFormatError,
    Journal,
    Note,
    Signifier,
    StorageError,
    Task,
    TaskState,
    load_journal,
    save_journal,
)
from bujo.storage import (
    MAX_FILE_BYTES,
    journal_from_dict,
    journal_to_dict,
)


@pytest.fixture
def rich(journal: Journal) -> Journal:
    """Journal contenant tous les types de données."""
    journal.create_collection("Lecture", "Mes livres é à ç")
    done = journal.add_task("Finie", "détail 日本語", signifiers=["*"])
    journal.complete_task(done.id)
    journal.add_task("Active", collection="Lecture")
    journal.migrate_task(journal.add_task("Migrée").id, "2026-11-04")
    journal.add_event("Dentiste", "2026-12-10", "14:30", "contrôle")
    journal.add_event("Fête", "2026-12-24")
    journal.add_note("Idée", "x", signifiers=["!", "*"], collection="lecture")
    return journal


def snapshot(journal: Journal) -> list[dict[str, Any]]:
    """Représentation comparable de toutes les entrées."""
    return journal_to_dict(journal)["entries"]


class TestRoundTrip:
    """Sauvegarder puis recharger redonne le même journal."""

    def test_round_trip(self, rich: Journal, tmp_path: Path) -> None:
        """Toutes les données survivent à un aller-retour."""
        path = save_journal(rich, tmp_path / "journal.json")
        loaded = load_journal(path)
        assert snapshot(loaded) == snapshot(rich)
        assert journal_to_dict(loaded) == journal_to_dict(rich)
        assert len(loaded) == len(rich)

    def test_types_and_states_restored(
        self, rich: Journal, tmp_path: Path
    ) -> None:
        """Les classes, états, signifiants et collections sont rétablis."""
        loaded = load_journal(save_journal(rich, tmp_path / "j.json"))
        by_name = {e.name: e for e in loaded.get_entries()}
        assert isinstance(by_name["Finie"], Task)
        assert by_name["Finie"].state is TaskState.DONE
        assert by_name["Finie"].signifiers == {Signifier.PRIORITY}
        # Deux tâches "Migrée" existent : l'ancienne (migrée) et la copie.
        states = {
            e.state for e in loaded.get_entries() if e.name == "Migrée"
        }
        assert states == {TaskState.MIGRATED, TaskState.TODO}
        event = by_name["Dentiste"]
        assert isinstance(event, Event)
        assert event.event_time == time(14, 30)
        assert by_name["Fête"].event_time is None
        note = by_name["Idée"]
        assert isinstance(note, Note)
        assert note.collection == "Lecture"
        assert loaded.get_collection("Lecture").description.startswith("Mes")

    def test_ids_and_dates_preserved(
        self, rich: Journal, tmp_path: Path
    ) -> None:
        """Identifiants et dates de création ne changent pas."""
        loaded = load_journal(save_journal(rich, tmp_path / "j.json"))
        for original in rich.get_entries():
            copy = loaded.get_entry(original.id)
            assert copy.created_at == original.created_at
            assert copy.log_date == original.log_date

    def test_loaded_journal_is_usable(
        self, rich: Journal, tmp_path: Path
    ) -> None:
        """Le journal rechargé est pleinement fonctionnel."""
        loaded = load_journal(
            save_journal(rich, tmp_path / "j.json"),
            today_provider=lambda: date(2027, 1, 1),
        )
        assert loaded.daily_log("2026-11-02")
        assert loaded.add_task("nouvelle").log_date == date(2027, 1, 1)
        assert len(loaded.index().months) >= 1
        # l'index par jour a bien été reconstruit :
        assert len(loaded.daily_log("2026-11-04")) == 1

    def test_empty_journal(self, journal: Journal, tmp_path: Path) -> None:
        """Un journal vide se sauvegarde et se recharge."""
        loaded = load_journal(save_journal(journal, tmp_path / "e.json"))
        assert len(loaded) == 0

    def test_file_is_readable_json_utf8(
        self, rich: Journal, tmp_path: Path
    ) -> None:
        """Le fichier est du JSON UTF-8 lisible (pas d'échappement)."""
        path = save_journal(rich, tmp_path / "j.json")
        text = path.read_text(encoding="utf-8")
        assert "日本語" in text
        assert json.loads(text)["format"] == "bujo-journal"

    def test_save_is_deterministic(
        self, rich: Journal, tmp_path: Path
    ) -> None:
        """Deux sauvegardes successives sont identiques."""
        a = save_journal(rich, tmp_path / "a.json").read_text("utf-8")
        b = save_journal(rich, tmp_path / "b.json").read_text("utf-8")
        assert a == b


class TestFileHandling:
    """Droits, atomicité, erreurs d'entrée-sortie."""

    @pytest.mark.skipif(os.name == "nt", reason="droits POSIX uniquement")
    def test_private_permissions(
        self, journal: Journal, tmp_path: Path
    ) -> None:
        """La sauvegarde n'est lisible que par son propriétaire."""
        path = save_journal(journal, tmp_path / "j.json")
        assert stat.S_IMODE(path.stat().st_mode) == 0o600

    def test_creates_parent_dirs(
        self, journal: Journal, tmp_path: Path
    ) -> None:
        """Les dossiers manquants sont créés."""
        path = save_journal(journal, tmp_path / "a" / "b" / "j.json")
        assert path.exists()

    def test_overwrite_and_no_temp_left(
        self, journal: Journal, tmp_path: Path
    ) -> None:
        """Écraser une sauvegarde ne laisse pas de fichier temporaire."""
        path = tmp_path / "j.json"
        save_journal(journal, path)
        journal.add_task("a")
        save_journal(journal, path)
        assert len(load_journal(path)) == 1
        assert [p.name for p in tmp_path.iterdir()] == ["j.json"]

    def test_failed_save_keeps_old_file(
        self, journal: Journal, tmp_path: Path
    ) -> None:
        """Si l'écriture échoue, il ne reste aucun résidu."""
        target = tmp_path / "dossier"
        target.mkdir()  # un dossier à la place du fichier : replace échoue
        with pytest.raises(StorageError):
            save_journal(journal, target)
        assert [p.name for p in tmp_path.iterdir()] == ["dossier"]

    def test_unwritable_location(
        self, journal: Journal, tmp_path: Path
    ) -> None:
        """Un dossier parent impossible à créer donne StorageError."""
        blocker = tmp_path / "fichier"
        blocker.write_text("x")
        with pytest.raises(StorageError):
            save_journal(journal, blocker / "j.json")

    def test_missing_file(self, tmp_path: Path) -> None:
        """Lire un fichier absent donne StorageError."""
        with pytest.raises(StorageError):
            load_journal(tmp_path / "absent.json")

    def test_not_utf8(self, tmp_path: Path) -> None:
        """Un fichier binaire donne StorageError."""
        path = tmp_path / "bin.json"
        path.write_bytes(b"\xff\xfe\x00\x80")
        with pytest.raises(StorageError):
            load_journal(path)

    def test_file_too_big(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Un fichier trop volumineux est refusé sans être lu."""
        monkeypatch.setattr("bujo.storage.MAX_FILE_BYTES", 10)
        path = tmp_path / "big.json"
        path.write_text("x" * 50)
        with pytest.raises(StorageError, match="volumineux"):
            load_journal(path)
        assert MAX_FILE_BYTES == 10 * 1024 * 1024

    def test_invalid_json(self, tmp_path: Path) -> None:
        """Du JSON mal formé donne InvalidFileFormatError."""
        path = tmp_path / "bad.json"
        path.write_text("{pas du json")
        with pytest.raises(InvalidFileFormatError):
            load_journal(path)

    def test_deeply_nested_json(self, tmp_path: Path) -> None:
        """Un JSON absurdement imbriqué ne fait pas planter le programme."""
        path = tmp_path / "deep.json"
        path.write_text("[" * 100_000)
        with pytest.raises(InvalidFileFormatError):
            load_journal(path)


def valid_data() -> dict[str, Any]:
    """Un petit document valide, à abîmer dans les tests."""
    return {
        "format": "bujo-journal",
        "version": 1,
        "collections": [{"name": "A", "created_at": "2026-11-02T08:00:00"}],
        "entries": [
            {
                "type": "task",
                "id": "t1",
                "name": "Tâche",
                "log_date": "2026-11-02",
                "created_at": "2026-11-02T08:00:00",
                "state": "todo",
                "collection": "A",
            },
            {
                "type": "event",
                "id": "e1",
                "name": "Evt",
                "log_date": "2026-11-02",
                "created_at": "2026-11-02T08:00:00",
                "event_date": "2026-12-01",
            },
            {
                "type": "note",
                "id": "n1",
                "name": "Note",
                "log_date": "2026-11-02",
                "created_at": "2026-11-02T08:00:00",
            },
        ],
    }


class TestValidation:
    """Un fichier n'est jamais cru sur parole."""

    def test_valid_minimal_document(self) -> None:
        """Les champs optionnels peuvent être absents."""
        journal = journal_from_dict(valid_data())
        assert len(journal) == 3
        assert journal.get_entry("t1").collection == "A"

    @pytest.mark.parametrize("root", [[], "texte", 42, None])
    def test_root_must_be_object(self, root: object) -> None:
        """La racine doit être un objet."""
        with pytest.raises(InvalidFileFormatError):
            journal_from_dict(root)

    def test_wrong_format_or_version(self) -> None:
        """Format ou version inconnus."""
        data = valid_data()
        data["format"] = "autre"
        with pytest.raises(InvalidFileFormatError, match="sauvegarde"):
            journal_from_dict(data)
        data = valid_data()
        data["version"] = 99
        with pytest.raises(InvalidFileFormatError, match="Version"):
            journal_from_dict(data)

    @pytest.mark.parametrize("key", ["collections", "entries"])
    def test_lists_required(self, key: str) -> None:
        """collections et entries doivent être des listes."""
        data = valid_data()
        data[key] = "pas une liste"
        with pytest.raises(InvalidFileFormatError, match=key):
            journal_from_dict(data)
        del data[key]
        with pytest.raises(InvalidFileFormatError, match=key):
            journal_from_dict(data)

    def test_entry_must_be_object(self) -> None:
        """Chaque entrée doit être un objet."""
        data = valid_data()
        data["entries"] = ["texte"]
        with pytest.raises(InvalidFileFormatError, match=r"entries\[0\]"):
            journal_from_dict(data)

    def test_unknown_type(self) -> None:
        """Type d'entrée inconnu."""
        data = valid_data()
        data["entries"][0]["type"] = "rappel"
        with pytest.raises(InvalidFileFormatError, match="type inconnu"):
            journal_from_dict(data)

    @pytest.mark.parametrize(
        "key", ["type", "id", "name", "log_date", "created_at", "state"]
    )
    def test_missing_required_field(self, key: str) -> None:
        """Un champ obligatoire absent est signalé avec sa position."""
        data = valid_data()
        del data["entries"][0][key]
        with pytest.raises(InvalidFileFormatError, match=r"entries\[0\]"):
            journal_from_dict(data)

    @pytest.mark.parametrize(
        ("key", "value"),
        [
            ("name", 42),
            ("id", ["x"]),
            ("description", {"a": 1}),
            ("log_date", 20261102),
            ("collection", 5),
            ("state", True),
        ],
    )
    def test_wrong_field_type(self, key: str, value: object) -> None:
        """Un champ du mauvais type est refusé."""
        data = valid_data()
        data["entries"][0][key] = value
        with pytest.raises(InvalidFileFormatError):
            journal_from_dict(data)

    @pytest.mark.parametrize(
        ("key", "value"),
        [
            ("name", "   "),
            ("log_date", "2026-13-45"),
            ("log_date", "demain"),
            ("created_at", "hier"),
            ("state", "fini"),
            ("signifiers", ["urgent"]),
            ("signifiers", "*"),
            ("signifiers", [1]),
            ("collection", "Inconnue"),
            ("collection", "  "),
        ],
    )
    def test_invalid_values(self, key: str, value: object) -> None:
        """Des valeurs invalides sont refusées avec la position."""
        data = valid_data()
        data["entries"][0][key] = value
        with pytest.raises(InvalidFileFormatError, match=r"entries\[0\]"):
            journal_from_dict(data)

    def test_event_fields(self) -> None:
        """Date et heure d'événement invalides."""
        data = valid_data()
        data["entries"][1]["event_date"] = "31/12/2026"
        with pytest.raises(InvalidFileFormatError):
            journal_from_dict(data)
        data = valid_data()
        data["entries"][1]["event_time"] = "25:99"
        with pytest.raises(InvalidFileFormatError):
            journal_from_dict(data)
        data = valid_data()
        del data["entries"][1]["event_date"]
        with pytest.raises(InvalidFileFormatError):
            journal_from_dict(data)

    def test_duplicate_ids(self) -> None:
        """Deux entrées de même identifiant sont refusées."""
        data = valid_data()
        data["entries"][1]["id"] = "t1"
        with pytest.raises(InvalidFileFormatError, match=r"entries\[1\]"):
            journal_from_dict(data)

    def test_bad_collections(self) -> None:
        """Collections : doublon, nom vide, champs invalides."""
        data = valid_data()
        data["collections"].append({"name": "a", "created_at": "2026-01-01"})
        with pytest.raises(InvalidFileFormatError, match=r"collections\[1\]"):
            journal_from_dict(data)
        data = valid_data()
        data["collections"] = [{"name": " ", "created_at": "2026-01-01"}]
        with pytest.raises(InvalidFileFormatError, match=r"collections\[0\]"):
            journal_from_dict(data)
        data = valid_data()
        data["collections"] = ["texte"]
        with pytest.raises(InvalidFileFormatError):
            journal_from_dict(data)
        data = valid_data()
        data["collections"] = [{"created_at": "2026-01-01"}]
        with pytest.raises(InvalidFileFormatError):
            journal_from_dict(data)

    def test_no_code_execution_possible(self, tmp_path: Path) -> None:
        """Contrairement à pickle, charger un fichier n'exécute rien."""
        path = tmp_path / "evil.json"
        path.write_text(
            json.dumps(
                {"format": "bujo-journal", "version": 1,
                 "collections": [], "entries": [
                     {"type": "__import__('os').system('echo pwned')"}
                 ]}
            )
        )
        with pytest.raises(InvalidFileFormatError):
            load_journal(path)


class TestLogging:
    """Les échecs de fichier laissent une trace ERROR."""

    def test_load_failure_is_logged(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Un chargement raté est tracé en ERROR."""
        with caplog.at_level("ERROR", logger="bujo"):
            with pytest.raises(StorageError):
                load_journal(tmp_path / "absent.json")
        assert "Chargement impossible" in caplog.text

    def test_invalid_content_is_logged(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Un contenu invalide est aussi tracé en ERROR."""
        path = tmp_path / "bad.json"
        path.write_text("[]")
        with caplog.at_level("ERROR", logger="bujo"):
            with pytest.raises(InvalidFileFormatError):
                load_journal(path)
        assert "Chargement impossible" in caplog.text

    def test_write_failure_is_logged(
        self,
        journal: Journal,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Une écriture ratée est tracée en ERROR."""
        target = tmp_path / "dossier"
        target.mkdir()
        with caplog.at_level("ERROR", logger="bujo"):
            with pytest.raises(StorageError):
                save_journal(journal, target)
        assert "Écriture impossible" in caplog.text

    def test_success_is_logged(
        self,
        journal: Journal,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Sauvegarde et chargement réussis sont tracés en INFO."""
        with caplog.at_level("INFO", logger="bujo"):
            path = save_journal(journal, tmp_path / "j.json")
            load_journal(path)
        assert "Journal sauvegardé" in caplog.text
        assert "Journal chargé" in caplog.text
