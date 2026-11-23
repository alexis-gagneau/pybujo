"""Tests de l'export Markdown."""

import os
import re
import stat
from pathlib import Path

import pytest

from bujo import (
    Journal,
    StorageError,
    collection_to_markdown,
    daily_log_to_markdown,
    monthly_log_to_markdown,
    save_markdown,
)
from bujo.export import escape_markdown


class TestEscape:
    """Échappement des caractères spéciaux."""

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("simple", "simple"),
            ("a*b_c", "a\\*b\\_c"),
            ("[lien](http://x)", "\\[lien\\](http://x)"),
            ("<script>", "\\<script\\>"),
            ("# titre", "\\# titre"),
            ("a|b", "a\\|b"),
            ("`code`", "\\`code\\`"),
            ("back\\slash", "back\\\\slash"),
            ("~~barré~~", "\\~\\~barré\\~\\~"),
            ("ligne1\nligne2\r\n  ligne3", "ligne1 ligne2 ligne3"),
        ],
    )
    def test_escape(self, raw: str, expected: str) -> None:
        """Les caractères spéciaux sont neutralisés."""
        assert escape_markdown(raw) == expected


class TestExports:
    """Documents Markdown produits."""

    def test_daily_log(self, journal: Journal) -> None:
        """Daily Log : titre, symboles échappés, descriptions."""
        task = journal.add_task("Rapport", "partie 2", signifiers=["*"])
        journal.add_event("Dentiste", "2026-11-10", "14:30")
        journal.add_note("Idée")
        done = journal.add_task("Finie")
        journal.complete_task(done.id)
        journal.migrate_task(task.id, "2026-11-03")
        assert daily_log_to_markdown(journal.daily_log()) == (
            "# Lundi 2 novembre 2026\n\n"
            "- \\* \\> Rapport : partie 2\n"
            "- ○ Dentiste (2026-11-10 14:30)\n"
            "- – Idée\n"
            "- × Finie\n"
        )

    def test_empty_daily_log(self, journal: Journal) -> None:
        """Un jour vide est signalé."""
        assert daily_log_to_markdown(journal.daily_log()) == (
            "# Lundi 2 novembre 2026\n\n_Aucune entrée._\n"
        )

    def test_monthly_log(self, journal: Journal) -> None:
        """Monthly Log : calendrier puis tâches."""
        journal.add_event("Dentiste", "2026-11-10", "14:30")
        journal.add_task("Rapport", signifiers=["*"])
        assert monthly_log_to_markdown(journal.monthly_log()) == (
            "# Novembre 2026\n\n"
            "## Calendrier\n\n"
            "- 10 mar. ○ Dentiste (14:30)\n\n"
            "## Tâches\n\n"
            "- \\* • Rapport\n"
        )

    def test_empty_monthly_log(self, journal: Journal) -> None:
        """Un mois vide est signalé."""
        text = monthly_log_to_markdown(journal.monthly_log(2027, 1))
        assert "_Aucun événement._" in text
        assert "_Aucune entrée._" in text

    def test_collection(self, journal: Journal) -> None:
        """Collection : titre, description puis entrées."""
        collection = journal.create_collection("Lecture", "Mes *livres*")
        journal.add_note("Dune", collection="Lecture")
        text = collection_to_markdown(
            collection, journal.collection_entries("Lecture")
        )
        assert text == "# Lecture\n\nMes \\*livres\\*\n\n- – Dune\n"

    def test_collection_without_description(self, journal: Journal) -> None:
        """Sans description, pas de paragraphe vide."""
        collection = journal.create_collection("Vide")
        assert collection_to_markdown(collection, []) == (
            "# Vide\n\n_Aucune entrée._\n"
        )

    def test_user_content_cannot_inject_markup(
        self, journal: Journal
    ) -> None:
        """Un nom malveillant ne produit ni HTML ni lien actif."""
        journal.add_task("<img src=x onerror=alert(1)>", "[clic](http://evil)")
        text = daily_log_to_markdown(journal.daily_log())
        # Aucun "<" ou "[" ne doit rester sans antislash devant.
        assert re.search(r"(?<!\\)[<\[]", text) is None
        assert "\\<img" in text
        assert "\\[clic\\]" in text

    def test_multiline_name_stays_on_one_line(self, journal: Journal) -> None:
        """Un nom multiligne ne casse pas la liste."""
        journal.add_task("ligne 1\n# faux titre")
        text = daily_log_to_markdown(journal.daily_log())
        assert "\n# faux" not in text
        assert "ligne 1 \\# faux titre" in text


class TestSave:
    """Écriture du fichier Markdown."""

    def test_save(self, journal: Journal, tmp_path: Path) -> None:
        """Le fichier est écrit en UTF-8."""
        journal.add_task("été")
        text = daily_log_to_markdown(journal.daily_log())
        path = save_markdown(text, tmp_path / "out" / "jour.md")
        assert path.read_text(encoding="utf-8") == text

    @pytest.mark.skipif(os.name == "nt", reason="droits POSIX uniquement")
    def test_shareable_permissions(self, tmp_path: Path) -> None:
        """Un export est partageable (644), contrairement à la sauvegarde."""
        path = save_markdown("# x\n", tmp_path / "x.md")
        assert stat.S_IMODE(path.stat().st_mode) == 0o644

    def test_save_error(self, tmp_path: Path) -> None:
        """Une destination impossible donne StorageError."""
        blocker = tmp_path / "f"
        blocker.write_text("x")
        with pytest.raises(StorageError):
            save_markdown("x", blocker / "x.md")
