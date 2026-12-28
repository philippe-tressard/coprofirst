"""Un mot de passe qui remplit les critères mais qu'on essaie en premier est refusé.

`Password1!` et `Azerty123!` passaient jusqu'au 26/12/2026 : ils portent une majuscule, un
chiffre et un caractère spécial. La règle compare la RACINE (`mots_de_passe_courants`).

Le refus vaut à la POSE d'un mot de passe, par la porte unique `verifier_robustesse` ; un
compte existant n'est jamais refusé à la connexion.
"""

from __future__ import annotations

import ast
import inspect
import time

import pytest
from fastapi import HTTPException

from app.config import get_settings
from app.demo import administrateur
from app.demo.personnages import PERSONNAGES
from app.routers import auth
from app.utils import mots_de_passe
from app.utils.mots_de_passe import MOT_DE_PASSE_COURANT, verifier_robustesse
from app.utils.mots_de_passe_courants import RACINES, _coeur, est_courant
from tests.aides_sources import modules_app

#: Chacun remplit les quatre critères : seule la règle des mots courants le refuse.
COURANTS = [
    "Password1!",
    "P@ssw0rd2026!",
    "Azerty123!",
    "Qwerty12#",
    "Motdepasse1!",
    "Mot-De-Passe-2026",
    "Eté-2026!",
    "Admin1234!",
    "B1envenue!",
    "Coprofirst#1",
    "Azertyazerty1!",
    "Aaaaaaaa1!",
    "A12345678!",
    "2026!Soleil",
    "Nicolas-1987",
    #  Trois lettres qui se suivent ou se répètent, et une année ou une suite de chiffres.
    "Abc12345!",
    "Aaa12345!",
    "Abc2026!",
    "Aze-1987",
]

LEGITIMES = [
    "Neuf-Robuste-1",
    "Phrase-De-Passe-Solide-2026!",
    "Soleil-Vert-42!",
    "Tournevis#Camion7",
    "aZ7-kp!Qm2vX",
    "Abricot-Lune-88",
    #  Presque sans lettres, mais des chiffres que rien n'enchaîne.
    "K-7402918356",
    "Abc-7402918356",
    "Tom-7402!",
]


@pytest.mark.parametrize("mot", COURANTS)
def test_un_mot_de_passe_courant_est_refuse(mot):
    with pytest.raises(HTTPException) as refus:
        verifier_robustesse(mot)
    assert (refus.value.status_code, refus.value.detail) == (400, MOT_DE_PASSE_COURANT)


@pytest.mark.parametrize("mot", LEGITIMES)
def test_un_mot_de_passe_personnel_passe(mot):
    verifier_robustesse(mot)


def test_les_criteres_se_disent_avant_le_mot_courant():
    """« password » manque de tout : on dit ce qu'il faut ajouter, pas qu'il est courant."""
    with pytest.raises(HTTPException) as refus:
        verifier_robustesse("password")
    assert refus.value.detail.startswith("Le mot de passe doit contenir")


def test_une_racine_s_ecrit_comme_elle_se_compare():
    """Une racine accentuée, en majuscule ou à chiffre ne serait jamais reconnue."""
    assert len(RACINES) > 100
    assert [r for r in sorted(RACINES) if not (r.isascii() and r.isalpha() and r.islower())] == []


def test_les_comptes_publics_de_la_demo_passent():
    """Refusés, ils feraient échouer la remise à zéro de la démo, chaque nuit."""
    assert [p.code for p in PERSONNAGES.values() if est_courant(p.mot_de_passe)] == []


def test_la_demo_publie_son_administrateur_et_protege_son_operateur(monkeypatch):
    """Le mot de passe de l'administrateur de la démo est publié exprès : « courant » n'y
    change rien, et le refuser arrêtait la remise à zéro (26/12/2026). L'opérateur est secret."""
    monkeypatch.setattr(get_settings(), "demo_admin_mot_de_passe", "Demo-2026!")
    monkeypatch.setattr(get_settings(), "demo_operateur_mot_de_passe", "")
    administrateur.verifier_avant_chargement()
    monkeypatch.setattr(get_settings(), "demo_operateur_mot_de_passe", "Demo-2026!")
    with pytest.raises(HTTPException) as refus:
        administrateur.verifier_avant_chargement()
    assert refus.value.detail == MOT_DE_PASSE_COURANT


def test_seule_la_demo_peut_declarer_un_mot_de_passe_public():
    declarants = [
        str(m.rel)
        for m in modules_app(minimum=100)
        for appel in ast.walk(m.arbre)
        if isinstance(appel, ast.Call)
        and any(k.arg == "public" for k in appel.keywords)
        and ast.unparse(appel.func).endswith(("verifier_robustesse", "poser_mot_de_passe"))
    ]
    assert set(declarants) == {"demo/administrateur.py", "utils/mots_de_passe.py"}


@pytest.mark.parametrize("motif", ["A{0}!a", "{0}", "a{0}", "@{0}", "{0}a", "a{0}a{0}a"])
@pytest.mark.parametrize("signe", ["1", "-", "é1"])
def test_le_temps_suit_la_longueur(motif, signe):
    """L'analyse reste immédiate sur un texte long : ses parcours sont linéaires."""
    long = motif.format(signe * 40_000)
    debut = time.process_time()
    est_courant(long)
    assert time.process_time() - debut < 1


@pytest.mark.parametrize(
    ("mot", "attendu"),
    [
        ("p@ssw0rd2026!", "p@ssw0rd"),
        ("2026!soleil", "soleil"),
        ("--$oleil-vert--", "$oleil-vert"),
        ("12@3", ""),
        ("1234", ""),
        ("", ""),
        ("a", "a"),
        ("abc1\n", "abc"),
        ("é1abc", "abc"),
    ],
)
def test_le_coeur_est_le_mot_sans_son_habillage(mot, attendu):
    assert _coeur(mot) == attendu


def test_la_connexion_n_applique_pas_la_regle():
    """Un compte qui a déjà un mot de passe courant se connecte : la règle vaut à la pose."""
    assert "_check_password_strength" not in inspect.getsource(auth.login)
    assert "est_courant" in inspect.getsource(mots_de_passe.verifier_robustesse)
