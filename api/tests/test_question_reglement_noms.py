"""Une citation ne montre un nom protégé qu'à l'administrateur — l'avis servi.

Ce qui est tenu ici :

- l'administration seule déclare et lit la liste des noms protégés (Ma résidence ›
  Règlement), qui ne sort ni de l'état de l'onglet pour les autres, ni de `GET /config` ;
- ce que l'avis recopie du texte réservé (citation, rubrique) ressort masqué pour le
  conseil et pour le copropriétaire, entier pour l'administrateur — un extrait non
  retrouvé dans le texte compris ;
- ce que l'assistant RÉDIGE (réponse, sections, réserves, ce qu'il dit d'un extrait) ne
  montre pas non plus un nom protégé à qui n'est pas l'administrateur — dans l'onglet, dans
  l'extrait du fil (masqué avant d'être coupé) et dans la FAQ, que tous lisent ;
- rien d'autre ne change : une question sans nom protégé se lit à l'identique pour les
  trois, et les autres champs de l'avis aussi.

Le masque lui-même est tenu par `test_noms_proteges.py`.
"""

from __future__ import annotations

import json

from sqlmodel import Session, select

from app.models.core import FaqItem, RoleUtilisateur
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


def _poser(moteur, assistant, noms: list[str] | None):
    """Le texte joint, les noms déclarés, puis une question du copropriétaire :
    `(admin, copropriétaire, conseil, réponse à la question posée)`."""
    admin = client_admin(moteur)
    assert joindre(admin, moteur, TEXTE_NOMME).status_code in (200, 201)
    if noms is not None:
        assert admin.put("/reglement/noms-proteges", json={"noms": noms}).status_code == 200
    assistant.ouvert = True
    proprio, _ = client_http(
        moteur, RoleUtilisateur.propriétaire, roles_json="propriétaire,résident"
    )
    posee = proprio.post("/reglement/questions", json={"question": "Le jardin ?"})
    assert posee.status_code == 201
    return admin, proprio, client_cs(moteur), posee


def _trois_lectures(moteur, assistant, noms: list[str] | None, *citations: str):
    """Une question du copropriétaire, lue par lui, par le conseil et par l'admin."""
    if citations:
        assistant.reponses["question_reglement"] = _reponse(*citations)
    admin, proprio, cs, posee = _poser(moteur, assistant, noms)
    lectures = {"posee": posee.json()}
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


# ── Ce que l'assistant RÉDIGE (14/12/2026) ──────────────────────────────────
#  Une réponse rédigée ne montre un nom protégé qu'à l'administrateur : le même masque,
#  au même lieu de service, pour la lecture, le fil et la publication dans la FAQ.

#: Les champs que le modèle rédige, servis avec l'avis.
CHAMPS_REDIGES = ("reponse", "reponse_sans_renvois", "selon_reglement", "synthese", "reserves")
#: …et, dans chaque extrait, ce qu'il en dit.
CHAMPS_REDIGES_EXTRAIT = ("reference", "apport")
#: Le nom chevauche la coupe de l'extrait du fil (200 caractères) : masqué après la
#: coupe, son prénom resterait.
_AVANT = (
    "Le jardin reste une partie privative réservée. " * 3
    + "Il est entretenu par la copropriété. Au profit de "
)
assert len(_AVANT + "Hélène ") <= 200 < len(_AVANT + "Hélène Durand")
AVANT_LE_NOM = "<p>" + _AVANT


def _reponse_redigee() -> str:
    return json.dumps(
        {
            "verdict": "sous_conditions",
            "reponse": f"{AVANT_LE_NOM}Hélène Durand [R1].</p>",
            "selon_reglement": "<p>L'acte de Maître Jean Dupont le dit.</p>",
            "synthese": "<p>Le jardin reste à Hélène Durand.</p>",
            "extraits": [
                {
                    "citation": CITATION_NOMMEE,
                    "reference": "Acte de Maître Jean Dupont",
                    "apport": "Servitude au profit de Hélène Durand",
                    "renvoi": "R1",
                }
            ],
            "reserves": "<p>Sauf accord de Hélène Durand.</p>",
        }
    )


def _rediges(avis: dict) -> str:
    textes = [avis[c] or "" for c in CHAMPS_REDIGES]
    textes += [e[c] for e in avis["extraits"] for c in CHAMPS_REDIGES_EXTRAIT]
    return " ".join(textes)


def test_une_reponse_redigee_ne_montre_un_nom_protege_qu_a_l_administrateur(moteur, assistant):
    assistant.reponses["question_reglement"] = _reponse_redigee()
    lues = _trois_lectures(moteur, assistant, ["Hélène Durand"])
    entier = _rediges(lues["admin"])
    assert "Hélène Durand" in entier and "Maître Jean Dupont" in entier  #  cas zéro
    for lecteur in ("posee", "proprio", "cs"):
        avis = lues[lecteur]
        masque = _rediges(avis)
        assert "Durand" not in masque and "Dupont" not in masque, lecteur
        assert avis["reponse"].endswith(f"Au profit de {JETON_NOM_MASQUE} [R1].</p>"), lecteur
        assert avis["synthese"] == f"<p>Le jardin reste à {JETON_NOM_MASQUE}.</p>", lecteur
        assert avis["extraits"][0]["reference"] == f"Acte de Maître {JETON_NOM_MASQUE}"
    assert JETON_NOM_MASQUE not in json.dumps(lues["admin"], ensure_ascii=False)
    assert lues["cs_en"]["synthese"] == "<p>Le jardin reste à [name withheld].</p>"


def _extrait_au_fil(http, question_id: int) -> str:
    items = http.get("/flux").json()["items"]
    return next(i["detail"] for i in items if i["id"] == f"qr_{question_id}")


def test_l_extrait_du_fil_est_masque_avant_d_etre_coupe(moteur, assistant):
    assistant.reponses["question_reglement"] = _reponse_redigee()
    admin, proprio, cs, posee = _poser(moteur, assistant, ["Hélène Durand"])
    qid = posee.json()["id"]
    assert "Hélène" in _extrait_au_fil(admin, qid)  #  cas zéro : le nom est dans la coupe
    for http in (proprio, cs):
        extrait = _extrait_au_fil(http, qid)
        assert "Hélène" not in extrait and "Durand" not in extrait


def test_une_question_sans_nom_protege_se_lit_a_l_identique_au_fil(moteur, assistant):
    admin, proprio, cs, posee = _poser(moteur, assistant, ["Hélène Durand"])
    qid = posee.json()["id"]
    entier = _extrait_au_fil(admin, qid)
    assert entier and JETON_NOM_MASQUE not in entier
    assert _extrait_au_fil(proprio, qid) == _extrait_au_fil(cs, qid) == entier


def test_la_faq_publiee_porte_la_version_masquee(moteur, assistant):
    """La FAQ se lit par tous : ce que l'administrateur y publie d'une réponse ne montre
    pas un nom protégé, même s'il le lit en entier dans l'onglet."""
    assistant.reponses["question_reglement"] = _reponse_redigee()
    admin, _, _, posee = _poser(moteur, assistant, ["Hélène Durand"])
    avis = posee.json()
    corps = {"categorie": "Règlement", "question": "Le jardin ?", "reponse": None}
    lue = next(q for q in admin.get("/reglement/questions").json() if q["id"] == avis["id"])
    corps["reponse"] = lue["reponse_sans_renvois"]
    assert "Hélène Durand" in corps["reponse"]  #  cas zéro : l'admin publie ce qu'il lit
    assert admin.post(f"/reglement/questions/{avis['id']}/faq", json=corps).status_code == 200
    with Session(moteur) as s:
        item = s.exec(select(FaqItem)).one()
    assert "Durand" not in item.reponse and JETON_NOM_MASQUE in item.reponse


def test_la_question_publiee_dans_la_faq_est_masquee_aussi(moteur, assistant):
    """La FAQ élargit le public au-delà de l'auteur : la question y entre masquée, et
    l'onglet la sert toujours telle que son auteur l'a écrite."""
    admin, _, _, posee = _poser(moteur, assistant, ["Hélène Durand"])
    avis = posee.json()
    corps = {
        "categorie": "Règlement",
        "question": "Le jardin de Hélène Durand ?",
        "reponse": avis["reponse_sans_renvois"],
    }
    assert admin.post(f"/reglement/questions/{avis['id']}/faq", json=corps).status_code == 200
    with Session(moteur) as s:
        item = s.exec(select(FaqItem)).one()
    assert item.question == f"Le jardin de {JETON_NOM_MASQUE} ?"
    assert next(q for q in admin.get("/reglement/questions").json())["question"] == "Le jardin ?"
