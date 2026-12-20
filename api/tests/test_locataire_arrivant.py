"""Le locataire arrivant que le conseil enregistre sur un lot (#3778).

Ce que le test tient, par les routes de `routers/bailleur/arrivants` et les utilitaires
qu'elles appellent :

- le conseil saisit un arrivant, avec ou sans copropriétaire inscrit — le bailleur est
  le SEUL copropriétaire inscrit du lot, sinon personne, jamais le membre du conseil ;
- saisir sur un lot déjà loué termine le bail en cours à la date d'arrivée ;
- un bail sans bailleur ne passe jamais par les routes que lisent les apps publiées
  (`tous-les-baux`, `GET|PATCH /baux/{id}`) : leur contrat dit `bailleur_id` entier ;
- l'inscription fait foi : un compte rattaché efface les coordonnées saisies, et le
  nom servi est celui du compte ;
- le copropriétaire qui se rattache au lot reprend le bail ;
- le locataire qui déclare son lot est rattaché au bail saisi à son nom, sans que ce
  bail le fasse passer pour « déjà loué à un autre ».
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlmodel import Session, select

from app.models.core import (
    LocationBail,
    Lot,
    RoleUtilisateur,
    StatutBail,
    StatutUtilisateur,
    TypeLien,
)
from app.routers.bailleur.arrivants import (
    ArrivantCreate,
    baux_du_conseil,
    corriger_arrivant,
    enregistrer_arrivant,
    terminer_arrivant,
)
from app.routers.bailleur.baux import get_bail, tous_les_baux, update_bail
from app.routers.bailleur.commun import BailTerminer, BailUpdate
from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur, bailleur_du_lot
from app.utils.locataire_du_bail import (
    COORDONNEES_SAISIES,
    baux_saisis_pour,
    noms_affiches,
    rattacher_compte,
)
from app.utils.rattachement_locataire import _deja_loue, rattacher_lots_declares
from app.utils.suppression_compte import supprimer_compte
from tests.aides_base import compte
from tests.aides_http import base_http, client_http
from tests.aides_location import lot_neuf, rattacher_au_lot
from tests.conftest import requete_de_test

ARRIVEE = date(2026, 12, 15)


def _lot(session, numero: str) -> Lot:
    return lot_neuf(session, numero)


def _rattacher(session, user, lot, type_lien=TypeLien.propriétaire) -> None:
    rattacher_au_lot(session, user, lot, type_lien)


def _conseil(session):
    return compte(session, prefixe="cs", roles_json="conseil_syndical")


def _arrivant(session, auteur, lot, **champs):
    data = ArrivantCreate(
        lot_ids=[lot.id], date_entree=ARRIVEE, **{"locataire_nom": "Durand", **champs}
    )
    (servi,) = enregistrer_arrivant(requete_de_test("/bailleur/arrivants"), data, auteur, session)
    return servi


# ── Le bailleur : le seul copropriétaire inscrit, sinon personne ──────────────


def test_sans_copropriétaire_inscrit_le_bail_n_a_pas_de_bailleur(session):
    cs = _conseil(session)
    lot = _lot(session, "A-1")

    servi = _arrivant(session, cs, lot, locataire_prenom="Alice", locataire_telephone="0600000000")

    assert servi.bailleur_id is None
    assert servi.locataire_nom_affiche == "Alice DURAND"
    assert servi.date_entree == ARRIVEE
    assert [b.id for b in baux_du_conseil(cs, session)] == [servi.id]


def test_le_seul_copropriétaire_inscrit_devient_le_bailleur_jamais_le_conseil(session):
    cs = _conseil(session)
    proprio = compte(session, prefixe="proprio", roles_json="propriétaire")
    lot = _lot(session, "A-2")
    _rattacher(session, proprio, lot)

    assert _arrivant(session, cs, lot).bailleur_id == proprio.id


def test_deux_copropriétaires_inscrits_le_bail_reste_sans_bailleur(session):
    """Une indivision : on ne choisit pas à qui reviennent les badges."""
    lot = _lot(session, "A-3")
    for prefixe in ("un", "deux"):
        _rattacher(session, compte(session, prefixe=prefixe, roles_json="propriétaire"), lot)

    assert bailleur_du_lot(session, lot.id) is None


def test_un_locataire_du_lot_n_en_est_pas_le_bailleur(session):
    lot = _lot(session, "A-4")
    _rattacher(session, compte(session, prefixe="loc"), lot, TypeLien.locataire)

    assert bailleur_du_lot(session, lot.id) is None


# ── Le remplacement ────────────────────────────────────────────────────────────


def test_un_arrivant_sur_un_lot_loué_termine_le_bail_en_cours(session):
    cs = _conseil(session)
    lot = _lot(session, "B-1")
    premier = _arrivant(session, cs, lot, locataire_nom="Martin")

    second = _arrivant(session, cs, lot)

    ancien = session.get(LocationBail, premier.id)
    assert ancien.statut == StatutBail.termine
    assert ancien.date_sortie_reelle == ARRIVEE
    assert session.get(LocationBail, second.id).statut == StatutBail.actif


# ── Les routes des apps publiées ne servent jamais un bail sans bailleur ───────


def test_les_routes_des_apps_ne_servent_pas_un_bail_sans_bailleur(session):
    cs = _conseil(session)
    servi = _arrivant(session, cs, _lot(session, "C-1"))

    assert servi.id not in [b.id for b in tous_les_baux(cs, session)]
    for geste in (
        lambda: get_bail(servi.id, cs, session),
        lambda: update_bail(
            requete_de_test(f"/bailleur/baux/{servi.id}", "PATCH"),
            servi.id,
            BailUpdate(notes="x"),
            cs,
            session,
        ),
    ):
        with pytest.raises(HTTPException) as refus:
            geste()
        assert refus.value.status_code == 409


def test_le_conseil_corrige_et_termine_un_bail_sans_bailleur(session):
    cs = _conseil(session)
    servi = _arrivant(session, cs, _lot(session, "C-2"))

    corrige = corriger_arrivant(
        requete_de_test(f"/bailleur/arrivants/{servi.id}", "PATCH"),
        servi.id,
        BailUpdate(locataire_prenom="Paul"),
        cs,
        session,
    )
    assert corrige.locataire_nom_affiche == "Paul DURAND"

    termine = terminer_arrivant(servi.id, BailTerminer(date_sortie_reelle=ARRIVEE), cs, session)
    assert termine.statut == StatutBail.termine


# ── L'inscription fait foi ─────────────────────────────────────────────────────


def test_rattacher_un_compte_efface_la_saisie_et_sert_le_nom_du_compte(session):
    lot = _lot(session, "D-1")
    loc = compte(session, prefixe="loc", prenom="Alice", nom="Martin")
    bail = LocationBail(
        lot_id=lot.id,
        date_entree=ARRIVEE,
        locataire_nom="Durand",
        locataire_email="ancien@exemple.test",
    )
    session.add(bail)
    session.commit()

    rattacher_compte(bail, loc.id)

    assert bail.locataire_id == loc.id
    assert all(getattr(bail, champ) is None for champ in COORDONNEES_SAISIES)
    assert noms_affiches(session, [bail]) == {bail.id: "Alice MARTIN"}


def test_un_compte_déjà_inscrit_au_courriel_saisi_est_rattaché_tout_de_suite(session):
    cs = _conseil(session)
    loc = compte(session, prefixe="loc", statut=StatutUtilisateur.locataire)

    servi = _arrivant(session, cs, _lot(session, "D-2"), locataire_email=loc.email)

    assert servi.locataire_id == loc.id
    assert servi.locataire_nom is None and servi.locataire_email is None


def test_le_compte_choisi_à_la_saisie_fait_foi(session):
    cs = _conseil(session)
    loc = compte(session, prefixe="loc", statut=StatutUtilisateur.locataire)

    servi = _arrivant(session, cs, _lot(session, "D-4"), locataire_id=loc.id, locataire_nom=None)

    assert servi.locataire_id == loc.id
    assert servi.locataire_nom is None


def test_ni_nom_ni_compte_l_arrivant_est_refusé():
    with pytest.raises(ValidationError):
        ArrivantCreate(lot_ids=[1], date_entree=ARRIVEE, locataire_nom="  ")


def test_un_arrivant_sur_plusieurs_lots_a_un_bail_par_lot_tous_rattachés_au_courriel(session):
    cs = _conseil(session)
    loc = compte(session, prefixe="loc", statut=StatutUtilisateur.locataire)
    lots = [_lot(session, "D-5"), _lot(session, "D-6")]

    servis = enregistrer_arrivant(
        requete_de_test("/bailleur/arrivants"),
        ArrivantCreate(
            lot_ids=[lot.id for lot in lots],
            date_entree=ARRIVEE,
            locataire_nom="Durand",
            locataire_email=loc.email,
        ),
        cs,
        session,
    )

    assert sorted(b.lot_id for b in servis) == sorted(lot.id for lot in lots)
    assert {(b.locataire_id, b.locataire_nom) for b in servis} == {(loc.id, None)}


def test_corriger_un_bail_rattaché_ignore_les_coordonnées_envoyées(session):
    """L'écran renvoie toujours les champs saisis : un compte rattaché les ignore."""
    cs = _conseil(session)
    loc = compte(session, prefixe="loc", statut=StatutUtilisateur.locataire)
    servi = _arrivant(session, cs, _lot(session, "D-3"), locataire_email=loc.email)

    corrige = corriger_arrivant(
        requete_de_test(f"/bailleur/arrivants/{servi.id}", "PATCH"),
        servi.id,
        BailUpdate(locataire_id=loc.id, locataire_nom="Durand", notes="arrivé"),
        cs,
        session,
    )
    assert corrige.locataire_nom is None
    assert corrige.notes == "arrivé"


# ── La reprise par le copropriétaire ───────────────────────────────────────────


def test_le_copropriétaire_qui_se_rattache_reprend_le_bail(session):
    cs = _conseil(session)
    lot = _lot(session, "E-1")
    servi = _arrivant(session, cs, lot)
    proprio = compte(session, prefixe="proprio", roles_json="propriétaire")
    _rattacher(session, proprio, lot)

    assert adopter_baux_sans_bailleur(session) == 1
    assert session.get(LocationBail, servi.id).bailleur_id == proprio.id
    #  Rejouable : rien de plus la seconde fois.
    assert adopter_baux_sans_bailleur(session) == 0


def test_le_bail_part_avec_le_compte_de_son_bailleur(session):
    """`bailleur_id` est facultatif depuis #3778 : la purge le délierait. L'étape 10 de
    `supprimer_compte` supprime le bail, comme avant (`SUPPRIMES_PAR_UNE_ETAPE`)."""
    cs = _conseil(session)
    proprio = compte(session, prefixe="proprio", roles_json="propriétaire")
    lot = _lot(session, "E-9")
    _rattacher(session, proprio, lot)
    servi = _arrivant(session, cs, lot)

    supprimer_compte(session, proprio.id)
    session.commit()

    assert session.get(LocationBail, servi.id) is None


# ── Le locataire qui déclare son lot ───────────────────────────────────────────


def test_le_locataire_qui_déclare_son_lot_reçoit_le_bail_saisi_à_son_nom(session):
    cs = _conseil(session)
    lot = _lot(session, "F-1")
    servi = _arrivant(session, cs, lot, locataire_prenom="Alice")
    loc = compte(
        session,
        prefixe="loc",
        prenom="Alice",
        nom="Durand",
        statut=StatutUtilisateur.locataire,
        nom_proprietaire="Martin",
    )

    assert [b.id for b in baux_saisis_pour(session, loc, [lot.id])] == [servi.id]
    #  Le bail saisi à son nom n'est pas « un autre locataire » : il ne bloque pas.
    assert not _deja_loue(session, [lot.id], loc.id, sauf_baux=[servi.id])

    rattacher_lots_declares(loc, [lot], session)
    session.commit()

    bail = session.get(LocationBail, servi.id)
    assert bail.locataire_id == loc.id
    assert bail.locataire_nom is None


def test_le_locataire_saisi_sur_son_logement_et_sa_cave_reçoit_les_deux_baux(session):
    """Un arrivant saisi sur plusieurs lots est UN foyer : ses baux viennent ensemble."""
    cs = _conseil(session)
    lots = [_lot(session, "F-3"), _lot(session, "F-4")]
    servis = enregistrer_arrivant(
        requete_de_test("/bailleur/arrivants"),
        ArrivantCreate(
            lot_ids=[lot.id for lot in lots],
            date_entree=ARRIVEE,
            locataire_nom="Durand",
            locataire_prenom="Alice",
        ),
        cs,
        session,
    )
    ids = [b.id for b in servis]
    loc = compte(
        session, prefixe="loc", prenom="Alice", nom="Durand", statut=StatutUtilisateur.locataire
    )

    assert sorted(b.id for b in baux_saisis_pour(session, loc, [lot.id for lot in lots])) == sorted(
        ids
    )
    assert not _deja_loue(session, [lot.id for lot in lots], loc.id, sauf_baux=ids)

    rattacher_lots_declares(loc, lots, session)
    session.commit()

    for bail_id in ids:
        bail = session.get(LocationBail, bail_id)
        assert (bail.locataire_id, bail.locataire_nom) == (loc.id, None)


def test_deux_arrivées_du_même_nom_ne_sont_pas_un_foyer(session):
    """Même nom, deux entrées : on ne choisit pas entre deux foyers."""
    cs = _conseil(session)
    un, deux = _lot(session, "F-5"), _lot(session, "F-6")
    _arrivant(session, cs, un)
    enregistrer_arrivant(
        requete_de_test("/bailleur/arrivants"),
        ArrivantCreate(lot_ids=[deux.id], date_entree=date(2026, 12, 1), locataire_nom="Durand"),
        cs,
        session,
    )
    loc = compte(session, prefixe="loc", nom="Durand", statut=StatutUtilisateur.locataire)

    assert baux_saisis_pour(session, loc, [un.id, deux.id]) == []


def test_un_autre_nom_ne_reçoit_pas_le_bail_saisi(session):
    cs = _conseil(session)
    lot = _lot(session, "F-2")
    _arrivant(session, cs, lot)
    autre = compte(session, prefixe="loc", nom="Martin", statut=StatutUtilisateur.locataire)

    assert baux_saisis_pour(session, autre, [lot.id]) == []
    assert _deja_loue(session, [lot.id], autre.id)


# ── Les droits ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("role", "attendu"),
    [(None, 401), (RoleUtilisateur.propriétaire, 403), (RoleUtilisateur.résident, 403)],
)
def test_seuls_le_conseil_et_l_administration_enregistrent_un_arrivant(role, attendu):
    with base_http() as moteur:
        http, _ = client_http(moteur, role)
        with Session(moteur) as s:
            lot = _lot(s, "G-1")
            corps = {"lot_ids": [lot.id], "locataire_nom": "Durand", "date_entree": "2026-12-15"}
        assert http.post("/bailleur/arrivants", json=corps).status_code == attendu
        assert http.get("/bailleur/baux-du-conseil").status_code == attendu
        with Session(moteur) as s:
            assert s.exec(select(LocationBail)).all() == []


def test_le_conseil_enregistre_par_la_route():
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            lot = _lot(s, "G-2")
            corps = {"lot_ids": [lot.id], "locataire_nom": "Durand", "date_entree": "2026-12-15"}
        reponse = http.post("/bailleur/arrivants", json=corps)
        assert reponse.status_code == 201, reponse.text
        assert reponse.json()[0]["bailleur_id"] is None
        inconnu = {**corps, "lot_ids": [987654]}
        assert http.post("/bailleur/arrivants", json=inconnu).status_code == 404
