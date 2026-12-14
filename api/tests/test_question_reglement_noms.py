"""Une citation ne montre un nom protégé qu'à l'administrateur — l'avis servi.

Ce qui est tenu ici :

- l'administration seule déclare et lit la liste des noms protégés (Ma résidence ›
  Règlement), qui ne sort ni de l'état de l'onglet pour les autres, ni de `GET /config` ;
- ce que l'avis recopie du texte réservé (citation, rubrique) ressort masqué pour le
  conseil et pour le copropriétaire, entier pour l'administrateur — un extrait non
  retrouvé dans le texte compris ;
- rien d'autre ne change : une question sans nom protégé se lit à l'identique pour les
  trois, et les autres champs de l'avis aussi.

Le masque lui-même est tenu par `test_noms_proteges.py`.
"""

from __future__ import annotations

import json

from app.models.core import RoleUtilisateur
from app.utils.visibility.noms_proteges import JETON_NOM_MASQUE
from tests.aides_http import client_http
from tests.aides_reglement import TEXTE, client_admin, client_cs, joindre
from tests.aides_reglement import assistant, moteur_fixture  # noqa: F401

#: Un acte FICTIF : les noms viennent de la liste blanche de `test_identites_fictives`.
TEXTE_NOMME = TEXTE + (
    "\n# LIVRE III — Acte modificatif (3 mars 2001)\n\n"
    "**⟦ MOD 2001 — PDF p. 2 ⟧**\n\n"
    "## SERVITUDE AU PROFIT DE HÉLÈNE DURAND\n\n"
    "L'acte reçu par Maître Jean DUPONT, notaire, réserve la jouissance du jardin à "
    "Madame Hélène Durand et à ses ayants droit.\n"
)
CITATION_NOMMEE = (
    "L'acte reçu par Maître Jean DUPONT, notaire, réserve la jouissance du jardin à "
    "Madame Hélène Durand"
)
#: Non retrouvée dans le texte : elle se masque aussi.
CITATION_INVENTEE = "Maître Dupont a seul qualité pour lever la servitude"

#: Les champs de l'avis qui dépendent déjà du lecteur.
SELON_LE_LECTEUR = {"modele", "peut_supprimer"}


def _reponse(*citations: str) -> str:
    return json.dumps(
        {
            "verdict": "sous_conditions",
            "reponse": "<p>Oui, selon l'acte modificatif.</p>",
            "extraits": [
                {"citation": c, "reference": "Livre III, p. 2", "apport": "Servitude"}
                for c in citations
            ],
            "reserves": "",
        }
    )


def _trois_lectures(moteur, assistant, noms: list[str] | None, *citations: str):
    """Une question du copropriétaire, lue par lui, par le conseil et par l'admin."""
    admin = client_admin(moteur)
    assert joindre(admin, moteur, TEXTE_NOMME).status_code in (200, 201)
    if noms is not None:
        assert admin.put("/reglement/noms-proteges", json={"noms": noms}).status_code == 200
    if citations:
        assistant.reponses["question_reglement"] = _reponse(*citations)
    assistant.ouvert = True
    proprio, _ = client_http(
        moteur, RoleUtilisateur.propriétaire, roles_json="propriétaire,résident"
    )
    posee = proprio.post("/reglement/questions", json={"question": "Le jardin ?"})
    assert posee.status_code == 201
    lectures = {"posee": posee.json()}
    cs = client_cs(moteur)
    lecteurs = (
        ("proprio", proprio, "fr"),
        ("cs", cs, "fr"),
        ("cs_en", cs, "en"),
        ("admin", admin, "fr"),
    )
    for nom, http, langue in lecteurs:
        lues = http.get("/reglement/questions", headers={"Accept-Language": langue}).json()
        lectures[nom] = next(q for q in lues if q["id"] == posee.json()["id"])
    return lectures


def test_seule_l_administration_declare_et_lit_les_noms(moteur, assistant):
    admin, cs = client_admin(moteur), client_cs(moteur)
    assistant.ouvert = True
    proprio, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    corps = {"noms": ["  Hélène Durand  ", "", "Hélène Durand", "Jean Dupont"]}
    assert cs.put("/reglement/noms-proteges", json=corps).status_code == 403
    assert proprio.put("/reglement/noms-proteges", json=corps).status_code == 403

    etat = admin.put("/reglement/noms-proteges", json=corps)
    assert etat.status_code == 200
    assert etat.json()["noms_proteges"] == ["Hélène Durand", "Jean Dupont"]
    assert admin.get("/reglement").json()["noms_proteges"] == ["Hélène Durand", "Jean Dupont"]
    for http in (cs, proprio):
        assert http.get("/reglement").json()["noms_proteges"] is None
    for http in (cs, proprio, client_http(moteur, None)[0]):
        assert "Durand" not in http.get("/config").text


def test_une_liste_trop_longue_ou_un_nom_trop_long_est_refuse(moteur):
    admin = client_admin(moteur)
    for noms in (["Durand"] * 101, ["x" * 121]):
        assert admin.put("/reglement/noms-proteges", json={"noms": noms}).status_code == 422


def test_une_citation_ne_montre_un_nom_protege_qu_a_l_administrateur(moteur, assistant):
    lues = _trois_lectures(moteur, assistant, ["Hélène Durand"], CITATION_NOMMEE, CITATION_INVENTEE)
    entier = lues["admin"]["extraits"]
    assert [e["citation"] for e in entier] == [CITATION_NOMMEE, CITATION_INVENTEE]
    assert entier[0]["verifie"] and not entier[1]["verifie"]
    assert entier[0]["rubrique"] == "SERVITUDE AU PROFIT DE HÉLÈNE DURAND"
    for lecteur in ("posee", "proprio", "cs"):
        extraits = lues[lecteur]["extraits"]
        assert [e["citation"] for e in extraits] == [
            f"L'acte reçu par Maître {JETON_NOM_MASQUE}, notaire, réserve la jouissance du "
            f"jardin à Madame {JETON_NOM_MASQUE}",
            f"Maître {JETON_NOM_MASQUE} a seul qualité pour lever la servitude",
        ], lecteur
        assert extraits[0]["rubrique"] == f"SERVITUDE AU PROFIT DE {JETON_NOM_MASQUE}"


def test_une_variante_du_nom_declare_est_attrapee(moteur, assistant):
    lues = _trois_lectures(moteur, assistant, ["HELENE durand"], CITATION_NOMMEE)
    assert lues["cs"]["extraits"][0]["citation"].endswith(f"Madame {JETON_NOM_MASQUE}")
    assert lues["admin"]["extraits"][0]["citation"] == CITATION_NOMMEE


def test_le_jeton_se_lit_dans_la_langue_du_lecteur(moteur, assistant):
    lues = _trois_lectures(moteur, assistant, ["Hélène Durand"], CITATION_NOMMEE)
    assert lues["cs_en"]["extraits"][0]["citation"].endswith("Madame [name withheld]")


def test_sans_liste_seul_le_motif_masque(moteur, assistant):
    lues = _trois_lectures(moteur, assistant, None, CITATION_NOMMEE)
    assert lues["cs"]["extraits"][0]["citation"] == (
        f"L'acte reçu par Maître {JETON_NOM_MASQUE}, notaire, réserve la jouissance du "
        "jardin à Madame Hélène Durand"
    )


def _sans_ce_qui_depend_du_lecteur(avis: dict) -> dict:
    return {k: v for k, v in avis.items() if k not in SELON_LE_LECTEUR}


def test_une_question_sans_nom_protege_se_lit_a_l_identique(moteur, assistant):
    """La réponse simulée par défaut ne cite aucun nom : les trois lisent le même avis."""
    lues = _trois_lectures(moteur, assistant, ["Hélène Durand"])
    entier = _sans_ce_qui_depend_du_lecteur(lues["admin"])
    assert JETON_NOM_MASQUE not in json.dumps(entier, ensure_ascii=False)
    for lecteur in ("posee", "proprio", "cs"):
        assert _sans_ce_qui_depend_du_lecteur(lues[lecteur]) == entier, lecteur


def test_seuls_les_champs_recopies_du_texte_changent(moteur, assistant):
    lues = _trois_lectures(moteur, assistant, ["Hélène Durand"], CITATION_NOMMEE)
    entier, masque = lues["admin"], lues["cs"]
    differents = {k for k in entier if k not in SELON_LE_LECTEUR and entier[k] != masque[k]}
    assert differents == {"extraits"}
    for e_entier, e_masque in zip(entier["extraits"], masque["extraits"]):
        assert {k for k in e_entier if e_entier[k] != e_masque[k]} == {"citation", "rubrique"}
