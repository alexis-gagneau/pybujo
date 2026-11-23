"""Tests de la recherche multi-critères."""

from datetime import date

import pytest

from bujo import (
    InvalidDateError,
    InvalidSearchError,
    InvalidSignifierError,
    Journal,
    Signifier,
    TaskState,
)
from bujo.search import normalize_text, search_entries


@pytest.fixture
def filled(journal: Journal) -> Journal:
    """Journal avec un échantillon varié d'entrées."""
    journal.create_collection("Travail")
    journal.add_task(
        "Rendre le rapport", "Partie finale", "2026-11-02",
        ["*"], "Travail",
    )
    journal.add_task("Faire les courses", "Pain et lait", "2026-11-03")
    journal.add_task("Appeler Éloïse", log_date="2026-11-05", signifiers="!")
    journal.add_event("Dentiste", "2026-11-20", log_date="2026-11-04")
    journal.add_note("Idée de PROJET", "Écrire une appli", "2026-11-04",
                     ["!", "*"])
    done = journal.add_task("Payer le loyer", log_date="2026-10-30")
    journal.complete_task(done.id)
    return journal


def names(entries: list) -> list[str]:
    """Extrait les noms pour des assertions lisibles."""
    return [e.name for e in entries]


class TestNormalize:
    """Normalisation du texte."""

    def test_normalize(self) -> None:
        """Casse et accents sont ignorés."""
        assert normalize_text("ÉLOÏSE Été") == "eloise ete"


class TestCriteria:
    """Chaque critère isolé."""

    def test_no_criteria_returns_all_sorted(self, filled: Journal) -> None:
        """Sans critère : tout, classé par date de log."""
        result = filled.search()
        assert len(result) == len(filled)
        dates = [e.log_date for e in result]
        assert dates == sorted(dates)
        assert result[0].name == "Payer le loyer"

    def test_stable_sort_for_same_day(self, journal: Journal) -> None:
        """À date égale, l'ordre d'ajout est conservé."""
        for name in ("c", "a", "b"):
            journal.add_task(name)
        assert names(journal.search()) == ["c", "a", "b"]

    def test_by_kind(self, filled: Journal) -> None:
        """Filtre par type : un seul ou plusieurs."""
        assert names(filled.search(kinds="event")) == ["Dentiste"]
        assert len(filled.search(kinds=["event", "note"])) == 2
        assert len(filled.search(kinds={"task"})) == 4

    def test_unknown_kind(self, filled: Journal) -> None:
        """Un type inconnu est refusé."""
        with pytest.raises(InvalidSearchError):
            filled.search(kinds="tâche")

    def test_by_signifier(self, filled: Journal) -> None:
        """Filtre par signifiant ; plusieurs = tous requis."""
        assert len(filled.search(signifiers="*")) == 2
        assert len(filled.search(signifiers=[Signifier.IDEA])) == 2
        both = filled.search(signifiers=["*", "!"])
        assert names(both) == ["Idée de PROJET"]

    def test_unknown_signifier(self, filled: Journal) -> None:
        """Un signifiant inconnu est refusé."""
        with pytest.raises(InvalidSignifierError):
            filled.search(signifiers="?")

    def test_by_state(self, filled: Journal) -> None:
        """Filtre par état : exclut aussi les notes et événements."""
        assert names(filled.search(states="done")) == ["Payer le loyer"]
        assert len(filled.search(states=[TaskState.TODO])) == 3
        assert len(filled.search(states=["todo", "done"])) == 4

    def test_unknown_state(self, filled: Journal) -> None:
        """Un état inconnu est refusé."""
        with pytest.raises(InvalidSearchError):
            filled.search(states="fini")

    def test_by_period(self, filled: Journal) -> None:
        """La période est inclusive des deux côtés."""
        result = filled.search(start="2026-11-03", end="2026-11-04")
        assert names(result) == [
            "Faire les courses",
            "Dentiste",
            "Idée de PROJET",
        ]
        assert len(filled.search(start="2026-11-05")) == 1
        assert len(filled.search(end=date(2026, 10, 31))) == 1

    def test_invalid_period(self, filled: Journal) -> None:
        """Début après fin, ou date invalide : erreur."""
        with pytest.raises(InvalidDateError):
            filled.search(start="2026-11-05", end="2026-11-01")
        with pytest.raises(InvalidDateError):
            filled.search(start="hier")

    def test_by_keyword(self, filled: Journal) -> None:
        """Mot-clé dans le nom ou la description, sans casse ni accent."""
        assert names(filled.search(keyword="rapport")) == [
            "Rendre le rapport"
        ]
        assert names(filled.search(keyword="PAIN")) == ["Faire les courses"]
        assert names(filled.search(keyword="eloise")) == ["Appeler Éloïse"]
        assert names(filled.search(keyword="projet")) == ["Idée de PROJET"]

    def test_all_terms_must_match(self, filled: Journal) -> None:
        """Plusieurs mots : tous doivent apparaître."""
        assert len(filled.search(keyword="pain lait")) == 1
        assert filled.search(keyword="pain rapport") == []

    @pytest.mark.parametrize("bad", ["", "   "])
    def test_empty_keyword(self, filled: Journal, bad: str) -> None:
        """Un mot-clé vide est refusé."""
        with pytest.raises(InvalidSearchError):
            filled.search(keyword=bad)

    def test_by_collection(self, filled: Journal) -> None:
        """Filtre par collection, casse et accents ignorés."""
        assert names(filled.search(collection="travail")) == [
            "Rendre le rapport"
        ]
        assert filled.search(collection="inconnue") == []


class TestCombined:
    """Critères combinés (ET)."""

    def test_combination(self, filled: Journal) -> None:
        """Type + signifiant + période + mot-clé."""
        result = filled.search(
            kinds="note",
            signifiers="*",
            start="2026-11-01",
            end="2026-11-30",
            keyword="appli",
        )
        assert names(result) == ["Idée de PROJET"]

    def test_combination_excludes(self, filled: Journal) -> None:
        """Un critère qui échoue exclut l'entrée."""
        assert filled.search(kinds="task", keyword="projet") == []

    def test_state_and_signifier(self, filled: Journal) -> None:
        """État + signifiant."""
        result = filled.search(states="todo", signifiers="*")
        assert names(result) == ["Rendre le rapport"]


class TestStandaloneFunction:
    """La fonction pure, sans journal."""

    def test_validation_even_if_empty(self) -> None:
        """Les critères invalides sont signalés même sans entrée."""
        with pytest.raises(InvalidSearchError):
            search_entries([], kinds="nope")

    def test_empty_list(self) -> None:
        """Rien à chercher : liste vide."""
        assert search_entries([], keyword="x") == []

    def test_search_does_not_change_journal(self, filled: Journal) -> None:
        """La recherche ne modifie rien."""
        before = list(filled.get_entries())
        filled.search(keyword="pain")
        assert filled.get_entries() == before
