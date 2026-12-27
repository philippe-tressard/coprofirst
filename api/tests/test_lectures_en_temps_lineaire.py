"""Les lectures d'un texte long restent en temps linéaire, au même résultat (#4230).

Le texte brut d'un contenu riche a son propre fichier, `test_texte_brut.py`.
"""

from types import SimpleNamespace

import pytest

from app.utils import noms
from app.utils.description_format import ReponseIllisible, lire_objet
from app.utils.etat_descriptif import _EN_TETE_CLE
from app.utils.question_reglement.extraits import Index
from app.utils.question_reglement.texte import _titre_de_l_en_tete
from app.utils.rapprochement_noms import _split_name_candidates
from app.utils.synthese_affaire import rassemblement
from tests.aides_durees import exiger_lineaire


def _objet(texte: str) -> None:
    with pytest.raises(ReponseIllisible):
        lire_objet(texte)


def _etat(texte: str):
    return rassemblement.etat_corrige(SimpleNamespace(contenu=texte))


@pytest.fixture(autouse=True)
def _toute_suite_est_une_correction(monkeypatch):
    monkeypatch.setattr(rassemblement, "est_correction", lambda _e: True)


LECTURES = {
    "noms d'une cellule": (_split_name_candidates, lambda n: f"a{' ' * n}b"),
    "nom chez un autre": (noms.nom_du_fichier_affiche, lambda n: f"a{' ' * n}b"),
    "en-tête d'une clé": (_EN_TETE_CLE.match, lambda n: f"a{' ' * n}b"),
    "réponse du modèle": (_objet, lambda n: f"```{' ' * n}b"),
    "titres du règlement": (Index, lambda n: f"# a{' ' * n}b\n## a{' ' * n}b"),
    "repères du règlement": (Index, lambda n: "⟦" * n),
    "titre de l'en-tête": (_titre_de_l_en_tete, lambda n: f"---\ntitle: a{' ' * n}b"),
    "en-tête sans titre": (_titre_de_l_en_tete, lambda n: f"---{chr(10) * n}b"),
    "état corrigé": (_etat, lambda n: "État : a" * n),
}


@pytest.mark.parametrize("lecture", LECTURES)
def test_la_lecture_reste_lineaire(lecture):
    lire, texte = LECTURES[lecture]
    exiger_lineaire(lambda n: lire(texte(n)), 4_000)


@pytest.mark.parametrize(
    "cellule, attendu",
    [
        ("DUPONT Jean ; Marie", ["DUPONT Jean", "Marie"]),
        ("A  et   B OU C", ["A", "B", "C"]),
        ("A ; et B/C &D+ E | F", ["A", "et B", "C", "D", "E", "F"]),
    ],
)
def test_les_noms_d_une_cellule(cellule, attendu):
    assert _split_name_candidates(cellule) == attendu


@pytest.mark.parametrize("texte", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Voici : {"a": 1} .'])
def test_l_objet_rendu_par_le_modele(texte):
    assert lire_objet(texte) == {"a": 1}


@pytest.mark.parametrize(
    "texte, attendu",
    [
        ('---\nlang: fr\ntitle: "Règlement"\n---\n', "Règlement"),
        ("---\ntitle: Règlement  \n---\n", "Règlement"),
        ("---\nlang: fr\n---\n", ""),
        ("Un texte\ntitle: autre\n", ""),
    ],
)
def test_le_titre_de_l_en_tete(texte, attendu):
    assert _titre_de_l_en_tete(texte) == attendu


def test_l_etat_change_par_une_correction():
    texte = "Correction : État : Ouvert → Chez le syndic ; Description modifiée"
    codes = {libelle: code for code, libelle in _libelles().items()}
    assert _etat(texte) == (codes["Ouvert"], codes["Chez le syndic"])
    assert _etat("Correction : Description modifiée") is None


def _libelles() -> dict:
    from app.routers.tickets.commun import STATUT_LABELS

    return STATUT_LABELS
