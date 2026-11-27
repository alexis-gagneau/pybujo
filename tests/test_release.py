"""Tests de la gestion de version et des scripts de release."""

import re
from pathlib import Path

import pytest

import bujo
from scripts.check_tag import check_tag, is_final, main, read_version

ROOT = Path(__file__).resolve().parent.parent


class TestVersion:
    """La version du package est cohérente."""

    def test_semver_format(self) -> None:
        """La version suit le format X.Y.Z (éventuellement préversion)."""
        assert re.fullmatch(r"\d+\.\d+\.\d+([abrc]+\d+)?", bujo.__version__)

    def test_script_reads_same_version(self) -> None:
        """Le script de release lit la même version que le package."""
        assert read_version() == bujo.__version__

    def test_changelog_mentions_version(self) -> None:
        """Le CHANGELOG contient une section pour la version courante."""
        changelog = ROOT / "CHANGELOG.md"
        if not changelog.exists():
            pytest.skip("CHANGELOG.md absent (arborescence partielle)")
        assert f"## [{bujo.__version__}]" in changelog.read_text("utf-8")

    def test_py_typed_marker_present(self) -> None:
        """Le marqueur de typage est dans le package."""
        assert (Path(bujo.__file__).parent / "py.typed").is_file()


class TestCheckTag:
    """Contrôle du tag Git."""

    def test_matching_tag(self) -> None:
        """Un tag identique à la version est accepté."""
        check_tag("v1.2.3", "1.2.3")

    @pytest.mark.parametrize(
        "tag", ["1.2.3", "v1.2.4", "version-1.2.3", "v", ""]
    )
    def test_bad_tag(self, tag: str) -> None:
        """Préfixe manquant ou version différente : refusé."""
        with pytest.raises(ValueError):
            check_tag(tag, "1.2.3")

    @pytest.mark.parametrize(
        ("version", "final"),
        [
            ("1.0.0", True),
            ("10.20.30", True),
            ("1.0.0rc1", False),
            ("1.0.0a1", False),
            ("1.0", False),
            ("1.0.0.dev1", False),
        ],
    )
    def test_is_final(self, version: str, final: bool) -> None:
        """Seules les versions X.Y.Z vont sur le vrai PyPI."""
        assert is_final(version) is final

    def test_read_version_missing(self, tmp_path: Path) -> None:
        """Un fichier sans __version__ lève une erreur claire."""
        init = tmp_path / "__init__.py"
        init.write_text("x = 1\n")
        with pytest.raises(ValueError, match="__version__"):
            read_version(init)


class TestMain:
    """Utilisation en ligne de commande."""

    def test_success_output(self, capsys: pytest.CaptureFixture) -> None:
        """Succès : version et final au format GITHUB_OUTPUT."""
        assert main(["check_tag.py", f"v{bujo.__version__}"]) == 0
        out = capsys.readouterr().out.splitlines()
        assert out[0] == f"version={bujo.__version__}"
        assert out[1] in ("final=true", "final=false")

    def test_mismatch(self, capsys: pytest.CaptureFixture) -> None:
        """Tag incorrect : code 1 et message sur stderr."""
        assert main(["check_tag.py", "v0.0.1"]) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "ERREUR" in captured.err

    def test_usage(self, capsys: pytest.CaptureFixture) -> None:
        """Mauvais nombre d'arguments : code 2."""
        assert main(["check_tag.py"]) == 2
        assert "Usage" in capsys.readouterr().err
