"""« Ma fiche » : le dossier d'une personne, lu par elle-même (#4026).

Ce que ce fichier tient :

1. **à qui** : tout compte connecté lit SA fiche ; aucune route ne reçoit d'identifiant, et
   celles des autres restent au conseil (`test_fiches_cs.py`) ;
2. **ce qu'elle ne montre pas** (`RETENUS`, arbitré le 24/12/2026) : ce que le conseil se dit,
   et les autres au-delà de leur nom — dans la réponse, sur ses champs, et dans le PDF, sur
   son texte ;
3. **les notes d'un bail** : au bailleur, jamais au locataire ;
4. **le même dossier** que celui du conseil : ce qui n'est pas retenu y est, à l'identique.
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session, select

from app.models.acces import Vigik
from app.models.copropriete import Lot
from app.models.core import LocationBail, RoleUtilisateur, TypeLien, UserLot, Utilisateur
from app.routers.admin.fiches_assemblage import fiche_de_soi, fiche_personne
from app.routers.admin.fiches_pdf import html_fiche_personne
from app.routers.admin.fiches_soi_schemas import MaFiche
from app.utils.types_acces import VIGIK
from tests.aides_badges import _badge
from tests.aides_base import compte
from tests.aides_fiches_cs import dossier_d_essai
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_pdf import besoin_weasyprint

#: Les champs du dossier du conseil que « Ma fiche » ne sert à aucune profondeur, hors de
#: `compte` (ses propres coordonnées).
RETENUS = frozenset(
    {
        "a_verifier",
        "commentaire",
        "exception_cs",
        "modifie_par_nom",
        "modifie_le",
        "courriel",
        "telephone",
        "locataire_email",
        "locataire_telephone",
        "bailleur_id",
        "locataire_id",
        "porteur_id",
        "mandant_id",
        "aidant_id",
        "fiche_sans_compte",
        "source",
    }
)


def _cles(valeur) -> set[str]:
    if isinstance(valeur, dict):
        return set(valeur) | {c for v in valeur.values() for c in _cles(v)}
    if isinstance(valeur, list):
        return {c for v in valeur for c in _cles(v)}
    return set()


def _dossier(moteur) -> dict:
    """Le dossier d'essai, plus un compte pour le locataire de Claire et deux textes sur le
    badge : celui que le conseil garde, celui qu'il adresse à l'occupant."""
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        paul = compte(s, prefixe="paul", prenom="Paul", nom="ROUSSEL", telephone="06 00 00 00 04")
        lien = TypeLien.locataire
        s.add(UserLot(user_id=paul.id, lot_id=ids["logement"], type_lien=lien, actif=True))
        bail = s.exec(select(LocationBail)).one()
        bail.locataire_id = paul.id
        badge = s.exec(select(Vigik)).one()
        #  Celui de Claire est confié à une infirmière ; Paul en a un second, par son bail.
        a_paul = _badge(s, VIGIK, code="V-0043", lot=s.get(Lot, ids["logement"]))
        a_paul.chez_locataire = True
        a_paul.bail_id = bail.id
        for objet in (badge, a_paul):
            objet.commentaire = "Remis en main propre"
            objet.exception_cs = True
            objet.note_occupant = "À rapporter au gardien"
            s.add(objet)
        s.commit()
        ids["paul"] = paul.id
    return ids


def _fiche(moteur, compte_id: int, langue: str = "fr") -> MaFiche:
    with Session(moteur) as s:
        return fiche_de_soi(s, s.get(Utilisateur, compte_id), langue)


def _html(fiche: MaFiche, langue: str = "fr") -> str:
    return html_fiche_personne(fiche, site_nom="R", logo_png=None, langue=langue)


# ── 1. À qui ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("route", ["/ma-fiche", "/ma-fiche/pdf"])
def test_un_anonyme_est_refuse(moteur, route):
    anonyme, _ = client_http(moteur, None)
    assert anonyme.get(route).status_code == 401


@pytest.mark.parametrize("role", [RoleUtilisateur.résident, RoleUtilisateur.conseil_syndical])
def test_chacun_lit_la_sienne_quoi_qu_il_demande(moteur, role):
    ids = _dossier(moteur)
    http, moi = client_http(moteur, role)
    for params in ({}, {"compte_id": ids["claire"]}, {"personne": ids["claire"]}):
        reponse = http.get("/ma-fiche", params=params)
        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["compte"]["id"] == moi
        assert "MERCIER" not in reponse.text


def test_la_route_sert_le_schema_sans_ce_qui_est_retenu(moteur):
    """Le contrat annoncé, à toute profondeur : un champ ajouté au schéma se verrait ici."""
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    reponse = http.get("/ma-fiche")
    assert reponse.status_code == 200
    schema = MaFiche.model_json_schema()
    champs = {
        champ
        for nom, definition in schema["$defs"].items()
        if nom != "CompteFiche"
        for champ in definition.get("properties", {})
    } | set(schema["properties"])
    assert len(champs) >= 40, "le relevé ne voit plus les champs de la fiche"
    assert not champs & RETENUS, champs & RETENUS
    assert set(reponse.json()) == set(schema["properties"])


# ── 2. Ce qu'elle ne montre pas ────────────────────────────────────────────────


@pytest.mark.parametrize("qui", ["claire", "paul"])
def test_ni_ce_que_le_conseil_se_dit_ni_les_coordonnees_des_autres(moteur, qui):
    ids = _dossier(moteur)
    fiche = _fiche(moteur, ids[qui])
    donnees = fiche.model_dump(mode="json")
    donnees.pop("compte")
    assert fiche.lots and fiche.baux and fiche.acces, "un dossier vide ne prouve rien"
    assert not _cles(donnees) & RETENUS, _cles(donnees) & RETENUS

    with Session(moteur) as s:
        autre = s.get(Utilisateur, ids["paul" if qui == "claire" else "claire"])
        secrets = [autre.email, autre.telephone]
    secrets += ["paul.roussel@exemple.test", "06 00 00 00 02", "06 00 00 00 03"]
    secrets += ["Remis en main propre", "vert sapin"]
    for texte in (fiche.model_dump_json(), _html(fiche)):
        for secret in secrets:
            assert secret not in texte, secret
    #  À la place du commentaire, ce que le conseil adresse à l'occupant.
    assert {a.note_occupant for a in fiche.acces} == {"À rapporter au gardien"}


def test_le_pdf_est_un_document_personnel(moteur):
    ids = _dossier(moteur)
    html = _html(_fiche(moteur, ids["claire"]))
    assert "Document personnel" in html and "Fiche de Claire MERCIER" in html
    for absent in ("Confidentiel", "À vérifier", "Exception CS", "Coordonnées"):
        assert absent not in html, absent
    assert "À rapporter au gardien" in html and "Paul ROUSSEL" in html
    anglais = _html(_fiche(moteur, ids["claire"], "en"), "en")
    assert "Personal document" in anglais and "Document personnel" not in anglais


# ── 3. Les notes d'un bail ─────────────────────────────────────────────────────


def test_les_notes_du_bail_restent_au_bailleur(moteur):
    ids = _dossier(moteur)
    (du_bailleur,) = _fiche(moteur, ids["claire"]).baux
    (du_locataire,) = _fiche(moteur, ids["paul"]).baux
    assert du_bailleur.id == du_locataire.id
    assert du_bailleur.notes == "Caution <b>versée</b>"
    assert du_locataire.notes is None
    assert "Caution" not in _html(_fiche(moteur, ids["paul"]))


def test_un_bail_sans_bailleur_ne_livre_pas_ses_notes(moteur):
    """`bailleur_id` vide (#3778) : personne n'en est le bailleur, le locataire non plus."""
    ids = _dossier(moteur)
    with Session(moteur) as s:
        s.add(
            LocationBail(
                lot_id=ids["place"],
                bailleur_id=None,
                locataire_id=ids["paul"],
                date_entree=date(2026, 12, 1),
                notes="Note du conseil",
            )
        )
        s.commit()
    fiche = _fiche(moteur, ids["paul"])
    assert len(fiche.baux) == 2
    assert "Note du conseil" not in fiche.model_dump_json()


# ── 4. Le même dossier ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("qui", ["claire", "paul"])
def test_ce_qui_n_est_pas_retenu_est_celui_du_conseil(moteur, qui):
    ids = _dossier(moteur)
    with Session(moteur) as s:
        personne = s.get(Utilisateur, ids[qui])
        conseil = compte(s, prefixe="cs", role=RoleUtilisateur.conseil_syndical)
        complete = fiche_personne(s, personne, conseil, "fr")
        soi = fiche_de_soi(s, personne, "fr")
    assert soi.compte == complete.compte
    assert soi.participation == complete.participation
    assert [lot.nom_du_lot for lot in soi.lots] == [lot.nom_du_lot for lot in complete.lots]
    assert [[p.nom for p in lot.occupants] for lot in soi.lots] == [
        [p.nom for p in lot.occupants] for lot in complete.lots
    ]
    assert [a.numero for a in soi.affaires] == [a.numero for a in complete.affaires]
    assert [(a.code, a.perimetre_libelle, a.porteur_nom) for a in soi.acces] == [
        (a.code, a.perimetre_libelle, a.porteur_nom) for a in complete.acces
    ]


@besoin_weasyprint
def test_l_export_rend_un_pdf(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    reponse = http.get("/ma-fiche/pdf")
    assert reponse.status_code == 200, reponse.text
    assert reponse.content.startswith(b"%PDF")
    assert "ma-fiche-" in reponse.headers["content-disposition"]
