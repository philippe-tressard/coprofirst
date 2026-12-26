"""Corriger ou résoudre une ligne d'import de lot ne lie que les personnes que ce geste ajoute.

L'écran renvoie toujours tous les occupants, même pour changer la seule note : ceux qui étaient
déjà sur la ligne gardent leur situation — lien éteint ou absent. Les ajouter reste un choix, qui
les rattache.
"""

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
    Telecommande,
    UserLot,
    Utilisateur,
    Vigik,
)
from app.utils.rattachement_locataire import (
    delier_locataire,
    lier_locataire,
    rendre_acces_declares,
)
from tests.aides_base import compte
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_vente import compte_de, vente_enregistree

ETEINT, ABSENT = "éteint", "absent"
SANS, AVEC = (None, False, False), (True, True, True)

pytestmark = pytest.mark.usefixtures("heure_hostile")


@pytest.fixture()
def http(moteur):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


def _ligne(moteur, statut, *, lien=ABSENT, nomme=True) -> dict:
    """Un lot, son Vigik, sa télécommande, sa ligne d'import, et un locataire qui n'y est pas ou
    plus. `nomme` : la ligne le cite encore."""
    with Session(moteur) as s:
        paul = compte(s, nom="Nouveau", prenom="Paul", statut=StatutUtilisateur.locataire)
        autre = compte(s, nom="Durand", statut=StatutUtilisateur.copropriétaire_bailleur)
        lots = [Lot(numero=n, type=TypeLot.appartement) for n in ("12", "14")]
        place = Lot(numero="50", type=TypeLot.parking)
        s.add_all([*lots, place])
        s.commit()
        s.add_all([Vigik(code="V1", lot_id=lots[0].id), Telecommande(code="T1", lot_id=place.id)])
        lui = json.dumps([{"user_id": paul.id, "type_lien": "locataire"}])
        lignes = [
            LotImport(numero=lot.numero, type_raw="ST", lot_id=lot.id, statut=statut)
            for lot in (lots[0], place)
        ]
        s.add_all(lignes)
        s.flush()
        for lot in (lots[0], place) if lien == ETEINT else ():
            lier_locataire(s, paul.id, [lot])
            rendre_acces_declares(s, paul.id, lot.id)
            delier_locataire(s, paul.id, lot.id)
        for ligne in lignes:
            ligne.utilisateurs_json = lui if nomme else "[]"
        s.commit()
        return {
            "paul": paul.id,
            "autre": autre.id,
            "lignes": [ligne.id for ligne in lignes],
            "ailleurs": lots[1].id,
        }


def _acces(moteur, qui) -> tuple:
    """(ses deux liens actifs, `None` s'il n'en a pas ; son Vigik ; sa télécommande)."""
    with Session(moteur) as s:
        liens = s.exec(select(UserLot).where(UserLot.user_id == qui)).all()
        actifs = all(lien.actif for lien in liens) if any(lien.actif for lien in liens) else None
        return actifs, *(s.exec(select(m)).one().user_id == qui for m in (Vigik, Telecommande))


def _corriger(http, ligne, *occupants, dits=None, **suite):
    """`dits` : ce que l'écran répond de chacun à « ajouté ici ? » ; rien, comme avant lui."""
    dits = {} if dits is None else {"rattacher": dits}
    corps = {"utilisateurs": [{"user_id": i, "type_lien": t, **dits} for i, t in occupants]}
    corps |= suite
    reponse = http.patch(f"/lots/admin/imports/{ligne}", json=corps)
    assert reponse.status_code == 200, reponse.text


@pytest.mark.parametrize("lien", [ETEINT, ABSENT])
def test_changer_la_note_ne_rattache_pas_qui_y_etait_deja(moteur, http, lien):
    ids = _ligne(moteur, StatutLotImport.resolu, lien=lien)
    for ligne in ids["lignes"]:
        _corriger(http, ligne, (ids["paul"], "locataire"), notes_admin="vu")
    assert _acces(moteur, ids["paul"]) == SANS


def test_la_liste_dit_qui_n_est_pas_rattache_et_le_remettre_le_rattache(moteur, http):
    """Retirée puis remise dans le même formulaire : c'est un choix, l'écran l'envoie."""
    ids = _ligne(moteur, StatutLotImport.resolu)

    def rattaches() -> set:
        lignes = http.get("/lots/admin/imports").json()
        return {o["rattache"] for ligne in lignes for o in ligne["utilisateurs"]}

    assert rattaches() == {False}
    remis = {"user_id": ids["paul"], "type_lien": "locataire", "rattacher": True}
    for ligne in ids["lignes"]:
        assert http.patch(f"/lots/admin/imports/{ligne}", json={"utilisateurs": [remis]}).is_success
    assert rattaches() == {True}
    assert _acces(moteur, ids["paul"]) == AVEC


def _coproprietaire_parti(moteur, ids) -> int:
    """Son lien de copropriétaire à ce lot est éteint ; rend la ligne du lot."""
    ligne = ids["lignes"][0]
    with Session(moteur) as s:
        lot = s.get(LotImport, ligne).lot_id
        s.add(UserLot(user_id=ids["autre"], lot_id=lot, type_lien="bailleur", actif=False))
        s.commit()
    return ligne


@pytest.mark.parametrize("vendu", [False, True])
def test_un_coproprietaire_parti_se_rattache_en_l_ajoutant(moteur, http, vendu):
    ids = _ligne(moteur, StatutLotImport.resolu, nomme=False)
    ligne = _coproprietaire_parti(moteur, ids)
    if vendu:
        with Session(moteur) as s:
            lot = s.get(Lot, s.get(LotImport, ligne).lot_id)
            vente_enregistree(s, [lot], vendeurs=[s.get(Utilisateur, ids["autre"])])
    _corriger(http, ligne, (ids["autre"], "bailleur"))
    with Session(moteur) as s:
        assert s.exec(select(UserLot)).one().actif


@pytest.mark.parametrize("lien", [ETEINT, ABSENT])
def test_changer_le_titre_de_qui_y_etait_deja_ne_le_rattache_pas(moteur, http, lien):
    ids = _ligne(moteur, StatutLotImport.resolu, lien=lien)
    for ligne in ids["lignes"]:
        _corriger(http, ligne, (ids["paul"], "propriétaire"))
    assert _acces(moteur, ids["paul"]) == SANS


def test_un_ecran_ouvert_avant_le_depart_ne_rattache_pas(moteur, http):
    """La ligne ne le nomme plus depuis son départ, l'écran si : il dit ne pas l'ajouter."""
    ids = _ligne(moteur, StatutLotImport.resolu, lien=ETEINT, nomme=False)
    for ligne in ids["lignes"]:
        _corriger(http, ligne, (ids["paul"], "locataire"), dits=False, notes_admin="vu")
    assert _acces(moteur, ids["paul"]) == SANS


def test_retirer_une_personne_la_detache_du_lot_de_la_ligne(moteur, http):
    """Son lien, et les badges qu'elle avait sur ce lot — jamais ceux du lot choisi ensuite."""
    ids = _ligne(moteur, StatutLotImport.resolu)
    with Session(moteur) as s:
        lots = [s.get(LotImport, i).lot_id for i in ids["lignes"]] + [ids["ailleurs"]]
        lier_locataire(s, ids["paul"], [s.get(Lot, i) for i in lots])
        s.commit()
    assert _acces(moteur, ids["paul"]) == AVEC
    _corriger(http, ids["lignes"][0], lot_id=ids["ailleurs"])
    _corriger(http, ids["lignes"][1])
    assert _acces(moteur, ids["paul"]) == (True, False, False)
    with Session(moteur) as s:
        assert [lien.lot_id for lien in s.exec(select(UserLot)).all()] == [ids["ailleurs"]]


def test_retirer_de_la_ligne_qui_est_deja_parti_garde_la_trace_de_son_depart(moteur, http):
    """Annuler une vente rétablit ce lien, et une autre ligne qui le nomme lit qu'il est parti."""
    ids = _ligne(moteur, StatutLotImport.resolu, lien=ETEINT)
    _corriger(http, ids["lignes"][0])
    with Session(moteur) as s:
        assert [lien.actif for lien in s.exec(select(UserLot)).all()] == [False, False]


def test_un_coproprietaire_parti_se_dit_aussi_a_la_resolution(moteur, http):
    ids = _ligne(moteur, StatutLotImport.lot_lie, nomme=False)
    ligne = _coproprietaire_parti(moteur, ids)
    _corriger(http, ligne, (ids["autre"], "bailleur"), dits=True)
    reponse = http.post(f"/lots/admin/imports/{ligne}/resoudre").json()
    assert (reponse["nb_liens"], len(reponse["deja_partis"])) == (0, 1)


def test_seule_la_personne_ajoutee_est_rattachee(moteur, http):
    ids = _ligne(moteur, StatutLotImport.resolu)
    _corriger(http, ids["lignes"][0], (ids["paul"], "locataire"), (ids["autre"], "bailleur"))
    assert _acces(moteur, ids["paul"]) == SANS
    with Session(moteur) as s:
        assert s.exec(select(UserLot)).one().user_id == ids["autre"]


@pytest.mark.parametrize("lien", [ETEINT, ABSENT])
def test_ajouter_une_personne_la_rattache_meme_deja_partie(moteur, http, lien):
    ids = _ligne(moteur, StatutLotImport.resolu, lien=lien, nomme=False)
    for ligne in ids["lignes"]:
        _corriger(http, ligne, (ids["paul"], "locataire"))
    assert _acces(moteur, ids["paul"]) == AVEC


def test_choisir_un_autre_lot_y_rattache_les_personnes_de_la_ligne(moteur, http):
    ids = _ligne(moteur, StatutLotImport.resolu)
    _corriger(http, ids["lignes"][0], (ids["paul"], "locataire"), lot_id=ids["ailleurs"])
    with Session(moteur) as s:
        lien = s.exec(select(UserLot)).one()
        assert (lien.user_id, lien.lot_id, lien.actif) == (ids["paul"], ids["ailleurs"], True)


@pytest.mark.parametrize("revenu_par_un_bail", [False, True])
def test_resoudre_une_ligne_rattache_ses_occupants(moteur, http, revenu_par_un_bail):
    """Ligne neuve, ou locataire parti puis revenu : le bail suffit, il ne rallume pas le lien."""
    ids = _ligne(moteur, StatutLotImport.lot_lie, lien=ETEINT if revenu_par_un_bail else ABSENT)
    with Session(moteur) as s:
        for ligne in ids["lignes"] if revenu_par_un_bail else ():
            lot = s.get(LotImport, ligne).lot_id
            s.add(LocationBail(lot_id=lot, bailleur_id=ids["autre"], locataire_id=ids["paul"]))
        s.commit()
    for ligne in ids["lignes"]:
        reponse = http.post(f"/lots/admin/imports/{ligne}/resoudre").json()
        assert (reponse["nb_liens"], reponse["deja_partis"]) == (1, [])
    assert _acces(moteur, ids["paul"]) == AVEC


def test_resoudre_laisse_de_cote_qui_est_parti_et_le_dit(moteur, http):
    ids = _ligne(moteur, StatutLotImport.lot_lie, lien=ETEINT)
    ligne = ids["lignes"][0]
    _corriger(http, ligne, (ids["paul"], "locataire"), (ids["autre"], "bailleur"))
    reponse = http.post(f"/lots/admin/imports/{ligne}/resoudre").json()
    assert (reponse["nb_liens"], reponse["deja_partis"]) == (1, ["Paul NOUVEAU"])
    assert _acces(moteur, ids["paul"]) == SANS
    #  Retiré de la ligne, il s'y ajoute : c'est le geste que l'écran indique.
    _corriger(http, ligne, (ids["autre"], "bailleur"), (ids["paul"], "locataire"))
    assert _acces(moteur, ids["paul"])[1]


@pytest.mark.parametrize("illisible", ["{", "null", '{"user_id": 1}', '["x"]'])
def test_une_ligne_illisible_n_empeche_pas_le_depart(moteur, illisible):
    ids = _ligne(moteur, StatutLotImport.resolu)
    with Session(moteur) as s:
        ligne = s.get(LotImport, ids["lignes"][0])
        ligne.utilisateurs_json = illisible
        lier_locataire(s, ids["paul"], [s.get(Lot, ligne.lot_id)])
        delier_locataire(s, ids["paul"], ligne.lot_id)
        s.commit()
        assert not s.exec(select(UserLot)).one().actif
        assert ligne.utilisateurs_json == illisible


@pytest.mark.parametrize("titre", ["locataire", " Locataire"])
def test_le_depart_retire_le_locataire_de_la_ligne(moteur, titre):
    ids = _ligne(moteur, StatutLotImport.resolu)
    with Session(moteur) as s:
        ligne = s.get(LotImport, ids["lignes"][0])
        ligne.utilisateurs_json = json.dumps([{"user_id": ids["paul"], "type_lien": titre}])
        lier_locataire(s, ids["paul"], [s.get(Lot, ligne.lot_id)])
        delier_locataire(s, ids["paul"], ligne.lot_id)
        s.commit()
        assert json.loads(ligne.utilisateurs_json) == []


def test_apres_une_vente_changer_la_note_ne_rattache_personne(moteur, http):
    """Le vendeur (lien éteint) et un homonyme que le fichier nommait (lien absent)."""
    with Session(moteur) as s:
        vendeur, homonyme = compte_de(s, "Ancien"), compte_de(s, "Ancien")
        acheteur = compte_de(s, "Nouveau")
        lot = Lot(numero="12", type=TypeLot.appartement)
        s.add(lot)
        s.commit()
        s.add_all(
            [
                UserLot(user_id=vendeur.id, lot_id=lot.id, type_lien="propriétaire", actif=False),
                UserLot(user_id=acheteur.id, lot_id=lot.id, type_lien="propriétaire", actif=True),
            ]
        )
        occupants = [(vendeur.id, "propriétaire"), (homonyme.id, "propriétaire")]
        ligne = LotImport(
            numero="12",
            type_raw="ST",
            lot_id=lot.id,
            nom_coproprietaire="ANCIEN",
            statut=StatutLotImport.lot_lie,
            importe_le=il_y_a_jours(90),
            utilisateurs_json=json.dumps([{"user_id": i, "type_lien": t} for i, t in occupants]),
        )
        s.add(ligne)
        s.commit()
        vente_enregistree(s, [lot], vendeurs=[vendeur], acheteurs=[acheteur])
        attendu, ligne_id = {acheteur.id}, ligne.id
    assert http.post("/lots/admin/imports/auto-resoudre").json()["resolus"] == 1
    _corriger(http, ligne_id, *occupants, notes_admin="vu")
    with Session(moteur) as s:
        liens = s.exec(select(UserLot).where(UserLot.actif == True)).all()  # noqa: E712
        assert {lien.user_id for lien in liens} == attendu
