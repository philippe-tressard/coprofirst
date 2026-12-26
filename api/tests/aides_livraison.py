"""Un ticket et sa PR, fictifs, pour les tests de la livraison du robot (#3735)."""

from __future__ import annotations

import pathlib
from datetime import datetime, timedelta

from app.utils.remontees_bug import contrat
from app.utils.remontees_bug import correctif as cf
from app.utils.remontees_bug import livraison as lv

CONDUCTEUR = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "poste" / "conduire-mep.sh"
SANS_NOEUD = CONDUCTEUR.parents[1] / "lib" / "lib-mep-sans-noeud.sh"
T0 = datetime(2026, 12, 20, 9, 0)
SUITE = "suite"
TETE, AUTRE_TETE = "a" * 40, "b" * 40
ROBOT = contrat.ROBOT_DE_TRI
TEST = cf.Fichier(chemin="api/tests/test_x.py", ajoutees=["def test_x(): ..."], nature="cree")
CODE = cf.Fichier(chemin="api/app/utils/x.py", ajoutees=["a = 2"], retirees=["a = 1"])
ECRAN = cf.Fichier(chemin="front/src/routes/x.svelte", ajoutees=["<b/>"], retirees=["<i/>"])


def fonctions_du_conducteur(*noms: str) -> str:
    """Le texte de ces fonctions du conducteur, à jouer avec des commandes factices."""
    source = CONDUCTEUR.read_text(encoding="utf-8") + SANS_NOEUD.read_text(encoding="utf-8")
    return "".join(
        source[(i := source.index(f"\n{nom}() {{")) : source.index("\n}\n", i) + 3] for nom in noms
    )


def commentaire(corps: str, minutes: int, auteur: str = "editeur", association: str = "OWNER"):
    if auteur != "editeur":
        association = "NONE"
    return lv.Commentaire(
        auteur=auteur, corps=corps, association=association, cree_le=T0 + timedelta(minutes=minutes)
    )


CORRECTIF = commentaire(cf.ENTETE_CORRECTIF + "\n\nPR ouverte", 0, ROBOT)


def pr_du_robot(**champs) -> lv.Pr:
    fichiers = champs.pop("fichiers", [CODE, TEST])
    return lv.Pr(
        **{
            "numero": 9,
            "etat": "ouverte",
            "auteur": ROBOT,
            "branche": "robot/signalement-7",
            "du_depot": True,
            "base": "dev",
            "tete": TETE,
            "cree_le": T0,
            "commits": [ROBOT],
            "adresse": "https://exemple.test/pr/9",
            "fichiers": fichiers,
            "nb_fichiers": len(fichiers),
            "fusion": "clean",
            **champs,
        }
    )


def situation(*commentaires, pr=None, **champs) -> lv.Situation:
    return lv.Situation(
        **{
            "numero": 7,
            "commentaires": [CORRECTIF, *commentaires],
            "pr": pr or pr_du_robot(),
            "controles": [lv.Controle(nom=SUITE, conclusion="success")],
            "exiges": ["suite"],
            **champs,
        }
    )


def geste(mesuree: lv.Situation, minutes: int = 5) -> str:
    return lv.decider(mesuree, T0 + timedelta(minutes=minutes)).geste


IMPORTANT = pr_du_robot(fichiers=[ECRAN, TEST])
ANNONCE = commentaire(lv.annonce(IMPORTANT, "editeur", T0), 10, ROBOT)
DOUZE_HEURES = 10 + 12 * 60
