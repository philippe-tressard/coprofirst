"""Corriger une ligne d'import de lot déjà résolue : le lot délié ou changé, la note vidée, le
titre changé se retrouvent dans les liens et les badges (#4176)."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot, TypeLot
from app.models.core import (
    LotImport,
    RoleUtilisateur,
    StatutLotImport,
    StatutUtilisateur,
    UserLot,
    Utilisateur,
)
from app.models.ventes import Vente, VenteEffet, VentePartie
from app.utils import horloge
from app.utils.rattachement_locataire import lier_locataire
from app.utils.resolution_lots import resoudre_imports
from app.utils.types_acces import TYPES_ACCES
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import conseil
from tests.aides_vente import compte_de, vendre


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


def _lien_d(s, resolue, qui) -> UserLot:
    return s.exec(
        select(UserLot).where(UserLot.user_id == resolue[qui], UserLot.lot_id == resolue["lot"])
    ).one()


def _bail(s, resolue) -> str:
    s.add(LocationBail(lot_id=resolue["lot"], locataire_id=resolue["paul"]))
    return "paul"


def _achat(s, resolue) -> str:
    lot, ancien = s.get(Lot, resolue["lot"]), compte_de(s, "Ancien")
    s.add(UserLot(user_id=ancien.id, lot_id=lot.id, type_lien="propriétaire"))
    s.commit()
    vendre(s, [lot], [ancien], [s.get(Utilisateur, resolue["zoe"])], acteur=conseil(s))
    return "zoe"


def _vendeur_reste(s, resolue) -> str:
    """Paul a vendu et reste locataire : c'est la vente qui le dit."""
    lot, paul = s.get(Lot, resolue["lot"]), s.get(Utilisateur, resolue["paul"])
    _lien_d(s, resolue, "paul").type_lien = "propriétaire"
    s.commit()
    suite = {"devenirs": [{"compte_id": paul.id, "devenir": "locataire"}]}
    vendre(s, [lot], [paul], [("Nouveau", "Ada")], acteur=conseil(s), **suite)
    lier_locataire(s, paul.id, [lot])
    return "paul"


def _achat_ancien(s, resolue) -> str:
    """Deux ans après, la vente ne sait plus qui a acheté : on ne retire pas le lot."""
    _achat(s, resolue)
    for modele in (VenteEffet, VentePartie):
        for reste in s.exec(select(modele)).all():
            s.delete(reste)
    s.exec(select(Vente)).one().dernier_lien = None
    return "tous"


def _achat_annule(s, resolue) -> None:
    _achat(s, resolue)
    s.exec(select(Vente)).one().annulee_le = horloge.maintenant()


def _bail_termine(s, resolue) -> None:
    s.add(LocationBail(lot_id=resolue["lot"], locataire_id=resolue["paul"], statut="termine"))


ORIGINES = [_bail, _achat, _vendeur_reste, _achat_ancien, _achat_annule, _bail_termine]


@pytest.mark.parametrize("vers", ["autre", None], ids=["autre-lot", "non-lie"])
@pytest.mark.parametrize("origine", ORIGINES, ids=lambda f: f.__name__.strip("_"))
def test_un_lien_venu_d_ailleurs_reste_a_l_ancien_lot(moteur, http, resolue, origine, vers):
    """Un bail en place ou une vente enregistrée le tient : corriger la ligne ne le défait pas."""
    with Session(moteur) as s:
        garde = origine(s, resolue)
        s.commit()
    titres = {"paul": "locataire", "zoe": "bailleur"}
    _enregistrer(http, resolue, lot_id=resolue[vers] if vers else None)
    restent = {(q, "lot", t) for q, t in titres.items() if garde in (q, "tous")}
    suivent = {(q, vers, t) for q, t in titres.items()} if vers else set()
    assert _liens(moteur, resolue) == restent | suivent
    b12 = A_LUI if garde in ("paul", "tous") else A_PERSONNE
    assert _mains(moteur, resolue) == {"B12": b12, "B14": A_LUI if vers else A_PERSONNE}


@pytest.mark.parametrize("meme_lot, reste", [(True, False), (False, True)])
def test_retirer_une_personne_ne_defait_que_son_lien_au_lot_de_la_ligne(
    moteur, http, resolue, meme_lot, reste
):
    """Sur le même lot, c'est un choix. La ligne partie sur un autre, elle n'y dit plus rien."""
    with Session(moteur) as s:
        _bail(s, resolue)
        s.commit()
    zoe = [{"user_id": resolue["zoe"], "type_lien": "bailleur", "rattacher": False}]
    _enregistrer(http, resolue, utilisateurs=zoe, lot_id=resolue["lot" if meme_lot else "autre"])
    assert (("paul", "lot", "locataire") in _liens(moteur, resolue)) == reste
    assert _mains(moteur, resolue)["B12"] == (A_LUI if reste else A_PERSONNE)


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
