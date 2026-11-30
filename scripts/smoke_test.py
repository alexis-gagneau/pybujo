"""Test de fumée du package installé.

À lancer *hors du dépôt*, dans un environnement vierge où seul le
package construit a été installé (``pip install dist/*.whl``). Il
vérifie que le package installé fonctionne vraiment : import, version,
cycle de vie d'une tâche, sauvegarde et rechargement JSON, présence du
marqueur ``py.typed``.

Usage : ``python smoke_test.py [version_attendue]``
"""

from __future__ import annotations

import sys
import tempfile
from importlib import metadata
from importlib.resources import files
from pathlib import Path


def run(expected_version: str | None = None) -> None:
    """Exécute les vérifications ; lève ``AssertionError`` au moindre échec.

    :param expected_version: version que le package doit déclarer.
    """
    import bujo

    # Le package doit venir de l'installation, pas du dossier courant.
    location = Path(bujo.__file__).resolve()
    assert "site-packages" in location.parts, (
        f"bujo importé depuis {location} : environnement non isolé."
    )

    installed = metadata.version("bujo-journal")
    assert installed == bujo.__version__, (installed, bujo.__version__)
    if expected_version is not None:
        assert installed == expected_version, (installed, expected_version)

    assert files("bujo").joinpath("py.typed").is_file(), "py.typed absent"

    journal = bujo.Journal()
    task = journal.add_task("Test de fumée", "vérification")
    journal.complete_task(task.id)
    assert journal.pending_tasks() == []

    with tempfile.TemporaryDirectory() as folder:
        path = bujo.save_journal(journal, Path(folder) / "journal.json")
        reloaded = bujo.load_journal(path)
    assert len(reloaded) == 1
    assert reloaded.get_entry(task.id).state is bujo.TaskState.DONE

    print(f"OK : bujo-journal {installed} fonctionne ({location.parent}).")


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else None)
