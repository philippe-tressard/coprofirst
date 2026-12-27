"""Corriger une ligne d'import de lot déjà résolue : le lot délié ou changé, la note vidée, le
titre changé se retrouvent dans les liens et les badges (#4176)."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from app.models.copropriete import Lot, TypeLot
from app.models.core import (
    LotImport,
    RoleUtilisateur,
    StatutLotImport,
    StatutUtilisateur,
    UserLot,
)
from app.utils.rattachement_locataire import lier_locataire
from app.utils.resolution_lots import resoudre_imports
from app.utils.types_acces import TYPES_ACCES
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`


@pytest.fixture()
def http(moteur):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


@pytest.fixture(params=sorted(TYPES_ACCES))
def resolue(request, moteur) -> dict:
    """Une ligne résolue sur le lot 12, qui nomme Paul (locataire) et Zoé (bailleur), rattachés."""
    t = TYPES_ACCES[request.param]
    with Session(moteur) as s:
        paul = compte(s, nom="Nouveau", prenom="Paul", statut=StatutUtilisateur.locataire)
        zoe = compte(
            s, nom="Durand", prenom="Zoé", statut=StatutUtilisateur.copropriétaire_bailleur
        )
        lots = [Lot(numero=n, type=TypeLot(sorted(t.types_lot)[0])) for n in ("12", "14")]
        s.add_all(lots)
        s.flush()
        s.add_all([t.modele(code=f"B{lot.numero}", lot_id=lot.id) for lot in lots])
        s.add(UserLot(user_id=zoe.id, lot_id=lots[0].id, type_lien="bailleur"))
        s.flush()
        lier_locataire(s, paul.id, [lots[0]])
        qui = [(paul.id, "locataire"), (zoe.id, "bailleur")]
        ligne = _ligne(lots[0].id, qui)
        s.add(ligne)
        s.commit()
        return {
            "type": t,
            "paul": paul.id,
            "zoe": zoe.id,
            "ligne": ligne.id,
            "lot": lots[0].id,
            "autre": lots[1].id,
        }


def _ligne(lot_id, qui, **champs) -> LotImport:
    return LotImport(
        numero="12",
        type_raw="ST",
        lot_id=lot_id,
        utilisateurs_json=json.dumps([{"user_id": i, "type_lien": t} for i, t in qui]),
        **{"statut": StatutLotImport.resolu, "notes_admin": "à revoir"} | champs,
    )


def _enregistrer(http, resolue, *, titres=("locataire", "bailleur"), **suite) -> dict:
    """Ce que l'écran envoie : le lot, tous les occupants — aucun n'est ajouté ici — et la note."""
    occupants = [
        {"user_id": resolue[q], "type_lien": t, "rattacher": False}
        for q, t in zip(("paul", "zoe"), titres)
    ]
    corps = {"lot_id": resolue["lot"], "utilisateurs": occupants, "notes_admin": "à revoir"} | suite
    reponse = http.patch(f"/lots/admin/imports/{resolue['ligne']}", json=corps)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def _liens(moteur, resolue) -> set:
    noms = {resolue[q]: q for q in ("paul", "zoe")}
    lots = {resolue[q]: q for q in ("lot", "autre")}
    with Session(moteur) as s:
        liens = s.exec(select(UserLot).where(UserLot.actif == True)).all()  # noqa: E712
        return {(noms[x.user_id], lots[x.lot_id], x.type_lien) for x in liens}


def _mains(moteur, resolue) -> dict:
    with Session(moteur) as s:
        badges = s.exec(select(resolue["type"].modele)).all()
        return {b.code: (b.user_id == resolue["paul"], b.chez_locataire) for b in badges}


A_LUI, A_PERSONNE = (True, True), (False, False)


def test_changer_la_note_ne_change_aucun_lien(moteur, http, resolue):
    assert _enregistrer(http, resolue, notes_admin="vu")["notes_admin"] == "vu"
    assert _liens(moteur, resolue) == {("paul", "lot", "locataire"), ("zoe", "lot", "bailleur")}
    assert _mains(moteur, resolue) == {"B12": A_LUI, "B14": A_PERSONNE}


@pytest.mark.parametrize("vide", [None, ""])
def test_une_note_videe_s_efface(http, resolue, vide):
    """L'écran envoie `null` quand le champ est vide."""
    assert _enregistrer(http, resolue, notes_admin=vide)["notes_admin"] is None


@pytest.mark.parametrize("tait", [False, True])
def test_changer_le_lot_deplace_les_liens_et_rend_les_badges(moteur, http, resolue, tait):
    """`tait` : la requête ne redit pas les occupants."""
    if tait:
        route = f"/lots/admin/imports/{resolue['ligne']}"
        assert http.patch(route, json={"lot_id": resolue["autre"]}).status_code == 200
    else:
        _enregistrer(http, resolue, lot_id=resolue["autre"])
    assert _liens(moteur, resolue) == {("paul", "autre", "locataire"), ("zoe", "autre", "bailleur")}
    assert _mains(moteur, resolue) == {"B12": A_PERSONNE, "B14": A_LUI}


def test_changer_le_lot_laisse_le_lien_qu_une_autre_ligne_porte(moteur, http, resolue):
    """Deux lignes pour le lot 12 : Zoé y reste par la seconde, Paul non."""
    with Session(moteur) as s:
        s.add(_ligne(resolue["lot"], [(resolue["zoe"], "bailleur")]))
        s.commit()
    _enregistrer(http, resolue, lot_id=resolue["autre"])
    assert _liens(moteur, resolue) == {
        ("paul", "autre", "locataire"),
        ("zoe", "autre", "bailleur"),
        ("zoe", "lot", "bailleur"),
    }


def test_delier_le_lot_defait_les_liens_et_remet_la_ligne_en_attente(moteur, http, resolue):
    vue = _enregistrer(http, resolue, lot_id=None)
    assert (vue["lot_id"], vue["statut"], vue["resolu_le"]) == (None, "en_attente", None)
    assert len(vue["utilisateurs"]) == 2, "la ligne garde qui elle nomme"
    assert _liens(moteur, resolue) == set()
    assert _mains(moteur, resolue) == {"B12": A_PERSONNE, "B14": A_PERSONNE}


def test_ne_pas_parler_du_lot_ne_le_delie_pas(moteur, http, resolue):
    route = f"/lots/admin/imports/{resolue['ligne']}"
    assert http.patch(route, json={"notes_admin": "vu"}).json()["lot_id"] == resolue["lot"]
    assert len(_liens(moteur, resolue)) == 2


@pytest.mark.parametrize(
    "titres, attendu, main",
    [
        (("bailleur", "bailleur"), {("paul", "bailleur"), ("zoe", "bailleur")}, A_PERSONNE),
        (("locataire", "propriétaire"), {("paul", "locataire"), ("zoe", "propriétaire")}, A_LUI),
    ],
    ids=["locataire-devient-bailleur", "bailleur-devient-propriétaire"],
)
def test_changer_le_titre_d_une_personne_rattachee(moteur, http, resolue, titres, attendu, main):
    _enregistrer(http, resolue, titres=titres)
    assert _liens(moteur, resolue) == {(qui, "lot", titre) for qui, titre in attendu}
    assert _mains(moteur, resolue)["B12"] == main


@pytest.mark.parametrize("nature, rendu", [("locataire", True), ("bailleur", False)])
@pytest.mark.parametrize("actif", [True, False])
def test_la_resolution_en_masse_retire_un_lien_sans_effacer_un_depart(
    moteur, resolue, nature, rendu, actif
):
    """Le classeur ne nomme plus Paul : son lien actif part, avec ses badges ; éteint, il reste la
    trace d'un départ, que l'annulation d'une vente relit."""
    with Session(moteur) as s:
        lien = s.exec(select(UserLot).where(UserLot.user_id == resolue["paul"])).one()
        lien.type_lien, lien.actif = nature, actif
        ligne = s.get(LotImport, resolue["ligne"])
        ligne.nom_coproprietaire, ligne.statut = "DURAND Zoé", StatutLotImport.lot_lie
        ligne.utilisateurs_json = json.dumps(
            [{"user_id": resolue[q], "type_lien": "bailleur"} for q in ("paul", "zoe")]
        )
        s.commit()
        assert resoudre_imports(s)["resolus"] == 1
        s.commit()
        restant = s.exec(select(UserLot).where(UserLot.user_id == resolue["paul"])).first()
        assert (restant is None) == actif
    if actif and rendu:
        assert _mains(moteur, resolue)["B12"] == A_PERSONNE
