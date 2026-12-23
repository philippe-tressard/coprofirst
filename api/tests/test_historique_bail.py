"""L'historique d'un bail : qui a fait quoi, quand, et qui le lit (#3974).

Ce que le test tient :

- chaque écriture sur un bail ou son inventaire laisse sa ligne, avec son auteur
  (🔒 `test_toute_ecriture_du_paquet_atteint_le_traceur` : une route neuve qui l'oublie
  fait échouer la CI) ;
- aucune donnée de la personne n'y entre : ni nom, ni courriel, ni téléphone, ni note ;
- le bailleur lit ses baux, pas ceux d'un autre ; le conseil lit tout ; le locataire lit le
  sien, terminé compris, sans les notes ni les gestes faits pour un autre locataire ;
- l'historique survit au bail, puis s'efface trois ans après sa fin.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models.acces import RemiseAcces
from app.models.bailleur import GesteBail, LocationBail, NatureGeste
from app.models.copropriete import Lot
from app.models.core import StatutUtilisateur, TypeLien
from app.routers.bailleur.acces import TransfertAccesIn, transferer_acces
from app.routers.bailleur.arrivants import corriger_arrivant
from app.routers.bailleur.baux import supprimer_bail, terminer_bail, update_bail
from app.routers.bailleur.commun import (
    BailTerminer,
    BailUpdate,
    ObjetCreate,
    ObjetUpdate,
    RetourObjet,
)
from app.routers.bailleur.historique import (
    baux_supprimes_du_conseil,
    historique_du_bailleur,
    historique_du_locataire,
    historique_pour_le_conseil,
    mes_baux_supprimes,
    mes_locations_supprimees,
)
from app.routers.bailleur.objets import (
    ajouter_objet,
    retour_objet,
    supprimer_objet,
    update_objet,
)
from app.routers.bailleur.vue_locataire import mes_locations
from app.utils import noms
from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur
from app.utils.locataire_du_bail import rattacher_compte
from app.utils.purge_historique_bail import CONSERVATION_ANS, purger_historique_bail
from app.utils.suppression_compte import supprimer_compte
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi, conseil, lot_neuf, rattacher_au_lot, vigik_du_lot
from tests.aides_sources import atteint, modules_app
from tests.conftest import requete_de_test

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

ENTREE = date(2026, 12, 1)


def _bail(session, numero: str = "12", *, locataire=None, bailleur=None):
    """Un bail en base, son bailleur propriétaire du lot, et son locataire."""
    bailleur = bailleur or compte(session, prefixe="bailleur")
    lot = lot_neuf(session, numero)
    rattacher_au_lot(session, bailleur, lot, TypeLien.propriétaire)
    bail = LocationBail(
        lot_id=lot.id,
        bailleur_id=bailleur.id,
        locataire_id=locataire.id if locataire else None,
        date_entree=ENTREE,
    )
    session.add(bail)
    session.commit()
    session.refresh(bail)
    return bail, bailleur


def _natures(session, bail_id: int) -> list[tuple]:
    lues = session.exec(
        select(GesteBail).where(GesteBail.bail_id == bail_id).order_by(GesteBail.id)
    ).all()
    return [(g.geste, g.acteur_id) for g in lues]


def _corriger(session, bail_id, user, **champs):
    update_bail(requete_de_test("/bailleur/baux"), bail_id, BailUpdate(**champs), user, session)


def _textes(lignes) -> list[str]:
    return [x.texte for x in lignes]


# ── Ce qui s'écrit ───────────────────────────────────────────────────────────


def test_chaque_geste_laisse_sa_ligne_et_son_auteur(session):
    bail, proprio = _bail(session)
    cle = ajouter_objet(
        bail.id, ObjetCreate(type="cle", libelle="Clé palière", quantite=2), proprio, session
    )
    update_objet(bail.id, cle.id, ObjetUpdate(quantite=3), proprio, session)
    retour_objet(bail.id, cle.id, RetourObjet(perdu=True), proprio, session)
    supprimer_objet(bail.id, cle.id, proprio, session)
    _corriger(session, bail.id, proprio, date_entree=date(2026, 12, 15))
    terminer_bail(bail.id, BailTerminer(date_sortie_reelle=date(2026, 12, 20)), proprio, session)
    assert _natures(session, bail.id) == [
        (g, proprio.id)
        for g in (
            "objet_remis",
            "objet_corrige",
            "objet_perdu",
            "objet_supprime",
            "corrige",
            "termine",
        )
    ]
    lignes = historique_du_bailleur(bail.id, proprio, session)
    assert _textes(lignes) == [
        "Bail terminé",
        "Bail corrigé",
        "Clé palière × 3 : retiré de l'inventaire",
        "Clé palière × 3 : déclaré perdu",
        "Clé palière × 2 : fiche corrigée",
        "Clé palière × 2 : remis au locataire",
    ]
    assert lignes[1].precisions == ["Date d'entrée : 01/12/2026 → 15/12/2026"]
    assert lignes[0].precisions == ["Date de sortie : 20/12/2026"]
    assert {x.auteur for x in lignes} == {noms.nom_auteur(proprio)}


def test_le_geste_du_conseil_sur_le_bail_d_un_bailleur_porte_le_nom_du_conseil(session):
    """Décidé le 23/12/2026 : « Garder, mais tracé »."""
    bail, proprio = _bail(session)
    cs = conseil(session)
    _corriger(session, bail.id, cs, date_entree=date(2026, 12, 2))
    assert _natures(session, bail.id) == [("corrige", cs.id)]
    (ligne,) = historique_du_bailleur(bail.id, proprio, session)
    assert ligne.auteur == noms.nom_auteur(cs)


def test_une_correction_qui_ne_change_rien_ne_laisse_rien(session):
    bail, proprio = _bail(session)
    _corriger(session, bail.id, proprio, date_entree=ENTREE)
    assert _natures(session, bail.id) == []


def test_aucune_donnee_de_la_personne_n_entre_dans_l_historique(session):
    """Le bail efface le courriel et le téléphone à sa fin ; l'historique, gardé trois ans,
    les aurait fait survivre."""
    cs = conseil(session)
    servi = arrivant_saisi(
        session,
        cs,
        lot_neuf(session, "14"),
        locataire_nom="Durand",
        locataire_prenom="Camille",
        locataire_email="camille@exemple.test",
        locataire_telephone="0600000000",
    )
    corriger_arrivant(
        requete_de_test("/bailleur/arrivants"),
        servi.id,
        BailUpdate(
            locataire_nom="Martin",
            locataire_email="autre@exemple.test",
            locataire_telephone="0611111111",
            notes="Doit encore un mois de loyer",
        ),
        cs,
        session,
    )
    ecrits = session.exec(select(GesteBail)).all()
    assert [g.geste for g in ecrits] == ["cree", "corrige"]
    brut = " ".join(f"{g.objet} {g.changements}" for g in ecrits)
    for secret in ("Durand", "Martin", "Camille", "exemple.test", "0600000", "0611111", "loyer"):
        assert secret not in brut, secret
    (derniere, _creation) = historique_pour_le_conseil(servi.id, cs, session)
    assert derniere.precisions == ["Notes", "Locataire", "Coordonnées du locataire"]


def test_l_inscription_du_locataire_et_la_reprise_par_le_bailleur_se_tracent(session):
    cs = conseil(session)
    lot = lot_neuf(session, "15")
    servi = arrivant_saisi(session, cs, lot)
    bail = session.get(LocationBail, servi.id)
    locataire, proprio = compte(session, prefixe="loc"), compte(session, prefixe="proprio")
    rattacher_compte(bail, locataire.id, inscription=True)
    rattacher_au_lot(session, proprio, lot, TypeLien.propriétaire)
    adopter_baux_sans_bailleur(session)
    session.commit()
    assert _natures(session, bail.id) == [
        ("cree", cs.id),
        ("locataire_inscrit", locataire.id),
        ("bailleur_inscrit", proprio.id),
    ]
    #  Le locataire inscrit après coup lit ce qui s'est fait avant : la remise des clés.
    assert _textes(historique_du_locataire(bail.id, locataire, session))[-1] == "Bail enregistré"


#: Ce que ces routes font ne touche ni au bail ni à son inventaire.
SANS_TRACE = {
    ("routers/bailleur/bienvenue.py", "publier_bienvenue"): "publie une actualité ; le bail "
    "n'est pas modifié, et l'actualité porte son auteur",
}


def _ecritures_du_paquet(modules) -> list[tuple[str, str]]:
    import ast

    return [
        (m.rel, f.name)
        for m in modules
        for f in m.arbre.body
        if isinstance(f, ast.FunctionDef)
        and any(
            isinstance(d, ast.Call)
            and isinstance(d.func, ast.Attribute)
            and d.func.attr in {"post", "put", "patch", "delete"}
            for d in f.decorator_list
        )
    ]


def test_toute_ecriture_du_paquet_atteint_le_traceur():
    """`tracer` pour le bail et l'inventaire, `RemiseAcces` pour les badges."""
    ecritures = _ecritures_du_paquet(modules_app("routers/bailleur"))
    assert len(ecritures) >= 12, f"{len(ecritures)} écriture(s) vue(s) : INCONNU"
    muettes = {e for e in ecritures if not atteint(*e, {"tracer", "RemiseAcces"})}
    assert muettes == set(SANS_TRACE), (
        f"écritures sans historique : {sorted(muettes - set(SANS_TRACE))} ; "
        f"exceptions périmées : {sorted(set(SANS_TRACE) - muettes)}"
    )


# ── Qui lit quoi ─────────────────────────────────────────────────────────────


def _refuse(appel) -> int:
    with pytest.raises(HTTPException) as refus:
        appel()
    return refus.value.status_code


def test_un_autre_bailleur_ni_un_autre_locataire_ne_lisent_rien(session):
    locataire = compte(session, prefixe="loc")
    bail, proprio = _bail(session, locataire=locataire)
    _autre_bail, autre = _bail(session, "13", locataire=compte(session, prefixe="loc2"))
    _corriger(session, bail.id, proprio, date_entree=date(2026, 12, 3))
    assert _refuse(lambda: historique_du_bailleur(bail.id, autre, session)) == 403
    assert _refuse(lambda: historique_du_locataire(bail.id, autre, session)) == 403
    #  Le bailleur ne passe pas par la route du locataire, ni l'inverse.
    assert _refuse(lambda: historique_du_locataire(bail.id, proprio, session)) == 403
    assert _refuse(lambda: historique_du_bailleur(bail.id, locataire, session)) == 403


def test_le_locataire_lit_son_bail_termine_sans_les_notes(session):
    locataire = compte(session, prefixe="loc")
    bail, proprio = _bail(session, locataire=locataire)
    _corriger(session, bail.id, proprio, notes="Paie en retard")
    _corriger(session, bail.id, proprio, notes="Relancé", date_entree=date(2026, 12, 4))
    terminer_bail(bail.id, BailTerminer(date_sortie_reelle=date(2026, 12, 20)), proprio, session)
    lues = historique_du_locataire(bail.id, locataire, session)
    assert _textes(lues) == ["Bail terminé", "Bail corrigé"]
    assert "Notes" not in " ".join(p for x in lues for p in x.precisions)
    #  Son ancien bailleur, lui, lit tout.
    assert len(historique_du_bailleur(bail.id, proprio, session)) == 3


def test_un_locataire_ne_lit_pas_ce_qui_s_est_fait_pour_le_precedent(session):
    """Le bail passe d'un compte à l'autre au crayon : l'historique se coupe là."""
    premier = compte(session, prefixe="un")
    second = compte(session, prefixe="deux", statut=StatutUtilisateur.locataire)
    bail, proprio = _bail(session, locataire=premier)
    ajouter_objet(bail.id, ObjetCreate(type="cle", libelle="Clé cave"), proprio, session)
    _corriger(session, bail.id, proprio, locataire_id=second.id)
    ajouter_objet(bail.id, ObjetCreate(type="cle", libelle="Clé garage"), proprio, session)
    assert _textes(historique_du_locataire(bail.id, second, session)) == [
        "Clé garage : remis au locataire",
        "Bail corrigé",
    ]
    assert _refuse(lambda: historique_du_locataire(bail.id, premier, session)) == 403


def test_les_badges_et_le_bail_se_lisent_en_une_liste(session):
    locataire = compte(session, prefixe="loc")
    bail, proprio = _bail(session, locataire=locataire)
    badge = vigik_du_lot(session, session.get(Lot, bail.lot_id), "V-77", user_id=proprio.id)
    transferer_acces(bail.id, TransfertAccesIn(vigik_ids=[badge.id]), proprio, session)
    ajouter_objet(bail.id, ObjetCreate(type="cle", libelle="Clé hall"), proprio, session)
    attendu = ["Clé hall : remis au locataire", "Vigik V-77 : remis au locataire"]
    assert _textes(historique_du_bailleur(bail.id, proprio, session)) == attendu
    assert _textes(historique_du_locataire(bail.id, locataire, session)) == attendu


def test_l_historique_survit_au_bail_supprime_pour_chacun_des_siens(session):
    locataire, cs = compte(session, prefixe="loc"), conseil(session)
    bail, proprio = _bail(session, locataire=locataire)
    _autre, etranger = _bail(session, "13")
    bail_id = bail.id
    ajouter_objet(bail_id, ObjetCreate(type="cle", libelle="Clé hall"), proprio, session)
    supprimer_bail(bail_id, cs, session)
    attendu = ["Bail supprimé", "Clé hall : remis au locataire"]
    for servis in (
        mes_baux_supprimes(proprio, session),
        baux_supprimes_du_conseil(cs, session),
        mes_locations_supprimees(locataire, session),
    ):
        (servi,) = servis
        assert servi.bail_id == bail_id and servi.lot_nom
        assert _textes(servi.historique) == attendu
    assert mes_baux_supprimes(etranger, session) == []
    assert mes_locations_supprimees(proprio, session) == []


def test_le_compte_du_bailleur_supprime_laisse_l_historique_sans_son_nom(session):
    locataire, cs = compte(session, prefixe="loc"), conseil(session)
    bail, proprio = _bail(session, locataire=locataire)
    ajouter_objet(bail.id, ObjetCreate(type="cle", libelle="Clé hall"), proprio, session)
    supprimer_compte(session, proprio.id)
    session.commit()
    (servi,) = baux_supprimes_du_conseil(cs, session)
    fin, remise = servi.historique
    assert (fin.texte, fin.auteur) == ("Bail supprimé", None)
    assert fin.precisions == ["Avec le compte du bailleur, supprimé"]
    assert remise.auteur == noms.ANCIEN_RESIDENT
    assert len(mes_locations_supprimees(locataire, session)) == 1


# ── Les baux du locataire ────────────────────────────────────────────────────


def test_le_locataire_lit_tous_ses_baux_sans_note_ni_contact_apres_la_fin(session):
    locataire = compte(session, prefixe="loc")
    proprio = compte(session, prefixe="bailleur", telephone="0600000001")
    encours, _ = _bail(session, "20", locataire=locataire, bailleur=proprio)
    fini, _ = _bail(session, "21", locataire=locataire, bailleur=proprio)
    _bail(session, "22", locataire=compte(session, prefixe="voisin"), bailleur=proprio)
    ajouter_objet(
        encours.id,
        ObjetCreate(type="cle", libelle="Clé hall", notes="Double chez le gardien"),
        proprio,
        session,
    )
    terminer_bail(fini.id, BailTerminer(date_sortie_reelle=date(2026, 12, 20)), proprio, session)
    servis = {b.id: b for b in mes_locations(locataire, session)}
    assert set(servis) == {encours.id, fini.id}
    assert servis[encours.id].bailleur_email == proprio.email
    assert servis[fini.id].bailleur_email is None and servis[fini.id].bailleur_telephone is None
    assert servis[fini.id].bailleur_nom == proprio.nom
    (objet,) = servis[encours.id].objets
    assert objet.libelle == "Clé hall" and not hasattr(objet, "notes")


# ── La purge ─────────────────────────────────────────────────────────────────


def _geste_date(session, bail_id: int, le: datetime, nature=NatureGeste.cree) -> None:
    session.add(GesteBail(bail_id=bail_id, lot_id=1, geste=nature.value, le=le))
    session.commit()


def _restants(session) -> set[int]:
    return set(session.exec(select(GesteBail.bail_id)).all())


def test_l_historique_s_efface_trois_ans_apres_la_fin_jamais_avant(session):
    assert CONSERVATION_ANS == 3
    encours, _ = _bail(session, "30")
    fini, proprio = _bail(session, "31")
    fini.statut, fini.date_sortie_reelle = "termine", date(2026, 12, 20)
    session.add(fini)
    supprime = 9999
    for bail_id in (encours.id, fini.id, supprime):
        _geste_date(session, bail_id, datetime(2026, 12, 1, 9))
    for bail_id in (encours.id, fini.id):
        session.add(
            RemiseAcces(
                type_acces="vigik",
                objet_id=1,
                code="V-1",
                bail_id=bail_id,
                geste="remis",
                le=datetime(2026, 12, 1, 9),
            )
        )
    session.commit()

    assert purger_historique_bail(session, date(2029, 11, 30)) == 0
    #  Le bail supprimé compte de son dernier geste, le terminé de sa sortie.
    assert purger_historique_bail(session, date(2029, 12, 1)) == 1
    assert _restants(session) == {encours.id, fini.id}
    assert purger_historique_bail(session, date(2029, 12, 19)) == 0
    assert purger_historique_bail(session, date(2029, 12, 20)) == 2, "le geste et le badge"
    #  Le bail en cours garde tout, quel que soit son âge.
    assert purger_historique_bail(session, date(2050, 1, 1)) == 0
    assert _restants(session) == {encours.id}
    assert session.exec(select(RemiseAcces.bail_id)).all() == [encours.id]


def test_un_geste_tardif_repousse_la_fin(session):
    """Un bail terminé avec une sortie ancienne garde la trace de qui l'a terminé."""
    fini, _ = _bail(session, "32")
    fini.statut, fini.date_sortie_reelle = "termine", date(2022, 1, 1)
    session.add(fini)
    _geste_date(session, fini.id, datetime(2026, 12, 1, 9), NatureGeste.termine)
    assert purger_historique_bail(session, date(2026, 12, 2)) == 0
    assert purger_historique_bail(session, date(2029, 12, 1)) == 1
