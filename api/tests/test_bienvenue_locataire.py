"""Le message de bienvenue que le conseil publie pour un locataire (#3935).

Ce que le test tient :

- **une fois par personne** : le second envoi est refusé (409), depuis n'importe lequel de
  ses baux, celui d'un lot ajouté ensuite compris ; un même membre du conseil accueille
  pourtant deux locataires ;
- **plus après deux mois** : le geste se retire, sur la plus ancienne entrée connue ;
- **les trois chemins se voient** : l'annonce que le locataire a publiée lui-même éteint le
  geste ; accueilli par le conseil puis inscrit, il n'en publie pas une seconde ;
- **ce qui SORT** : ni courriel, ni téléphone, ni note, ni numéro de lot, ni étage — dans
  l'actualité et dans le texte envoyé au groupe ;
- **le groupe** : son lien mène aux consignes (#3969) ; rien sans la case ; diffusion éteinte, rien ne part et la réponse le dit.
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlmodel import Session, select

from app.models.core import (
    Batiment,
    ConfigSite,
    Copropriete,
    LocationBail,
    StatutUtilisateur,
    Ticket,
    TypeLot,
    Utilisateur,
)
from app.routers.admin.arrivants import AccueilArrivantBody, accueil_arrivant_me
from app.routers.bailleur.arrivants import baux_du_conseil, terminer_arrivant
from app.routers.bailleur.bienvenue import BienvenueIn, publier_bienvenue
from app.routers.bailleur.commun import BailTerminer
from app.routers.tickets.actualite import diffuser_actualite
from app.utils import horloge
from app.utils.bienvenue_locataire import accueillir
from app.utils.liens import adresse_du_site
from app.utils.locataire_du_bail import rattacher_compte
from app.utils.whatsapp_message import construire_message
from tests.aides_base import compte, moteur_de_test
from tests.aides_location import ARRIVEE, arrivant_saisi, conseil, lot_neuf

#: Ce que le bail porte et que personne ne doit lire dans le message.
TUS_PAR_LE_MESSAGE = {
    "locataire_email": "ne-doit-pas-sortir@exemple.test",
    "locataire_telephone": "0600000000",
    "notes": "NOTE-DU-CONSEIL",
}


@pytest.fixture(autouse=True)
def _au_jour_de_la_demande(monkeypatch):
    """Le jour est FIXÉ : `ARRIVEE` deviendrait ancienne le 15/02/2027, et la suite rouge."""
    monkeypatch.setattr(horloge, "aujourd_hui", lambda: date(2026, 12, 23))


def _batiment(session, numero="3") -> Batiment:
    copro = Copropriete(nom="Copro test", adresse="1 rue Test")
    session.add(copro)
    session.commit()
    bat = Batiment(numero=numero, copropriete_id=copro.id)
    session.add(bat)
    session.commit()
    session.refresh(bat)
    return bat


def _lot(session, numero, bat=None, type_lot=None):
    lot = lot_neuf(session, numero)
    lot.batiment_id = bat.id if bat else None
    if type_lot:
        lot.type = type_lot
    session.add(lot)
    session.commit()
    return lot


def _publier(session, bail_id, cs, whatsapp=False):
    taches = BackgroundTasks()
    rendu = publier_bienvenue(bail_id, BienvenueIn(partager_whatsapp=whatsapp), taches, cs, session)
    return session.get(Ticket, rendu.ticket_id), rendu, taches


def _servi(session, cs, bail_id):
    return next(b for b in baux_du_conseil(cs, session) if b.id == bail_id)


def _annonces(session, nom):
    return session.exec(select(Ticket).where(Ticket.titre.contains(nom))).all()


def _allumer_le_groupe(session):
    for cle, valeur in {
        "whatsapp_enabled": "1",
        "whatsapp_api_url": "http://whatsapp-bridge:3000",
        "whatsapp_group_id": "groupe-de-test",
    }.items():
        session.merge(ConfigSite(cle=cle, valeur=valeur))
    session.commit()


def test_le_message_ne_part_qu_une_fois_par_personne(session):
    cs, bat = conseil(session), _batiment(session)
    appart = arrivant_saisi(session, cs, _lot(session, "B-1", bat), locataire_prenom="Alice")
    parking = arrivant_saisi(
        session, cs, _lot(session, "B-401", type_lot=TypeLot.parking), locataire_prenom="Alice"
    )
    assert not _servi(session, cs, appart.id).bienvenue_publiee

    annonce, _, _ = _publier(session, parking.id, cs)

    #  Publié depuis le PARKING : le bâtiment dit est celui du logement.
    assert annonce.titre.endswith("— Bâtiment 3")
    assert annonce.batiment_id == bat.id
    for bail in (appart, parking):
        assert _servi(session, cs, bail.id).bienvenue_publiee
        with pytest.raises(HTTPException) as refus:
            _publier(session, bail.id, cs)
        assert refus.value.status_code == 409
        session.rollback()
    #  Une cave ajoutée ensuite ne rouvre pas le geste.
    cave = arrivant_saisi(
        session, cs, _lot(session, "B-201", type_lot=TypeLot.cave), locataire_prenom="Alice"
    )
    assert cave.bienvenue_publiee
    with pytest.raises(HTTPException):
        _publier(session, cave.id, cs)


def test_une_entree_inconnue_ne_change_pas_qui_est_accueilli(session):
    """Sans date d'entrée (#3956) : une personne à deux lots reste une, deux prénoms sous le
    même nom restent deux — chacun son message."""
    cs, bat = conseil(session), _batiment(session)

    def saisir(numero, prenom, entree, **champs):
        lot = _lot(session, numero, **champs)
        return arrivant_saisi(session, cs, lot, locataire_prenom=prenom, date_entree=entree)

    appart = saisir("B-20", "Alice", ARRIVEE, bat=bat)
    parking = saisir("B-420", "Alice", None, type_lot=TypeLot.parking)
    homonyme = saisir("B-21", "Paul", None, bat=bat)

    _publier(session, parking.id, cs)
    assert _servi(session, cs, appart.id).bienvenue_publiee
    assert not _servi(session, cs, homonyme.id).bienvenue_publiee
    _publier(session, homonyme.id, cs)


@pytest.mark.parametrize(
    "entree,ancienne",
    [
        (date(2026, 10, 24), False),  # deux mois demain
        (date(2026, 10, 23), True),  # deux mois jour pour jour
        (date(2020, 1, 1), True),
        (None, False),  # inconnue (#3956) : le jour de la saisie n'en est pas une
    ],
)
def test_le_geste_se_retire_deux_mois_apres_l_entree(session, entree, ancienne):
    cs = conseil(session)
    bail = arrivant_saisi(session, cs, _lot(session, "B-30"), date_entree=entree)
    assert _servi(session, cs, bail.id).arrivee_ancienne is ancienne
    #  Le serveur juge de même : une app publiée peut encore montrer le bouton.
    if ancienne:
        with pytest.raises(HTTPException) as refus:
            _publier(session, bail.id, cs)
        assert refus.value.status_code == 409
    else:
        _publier(session, bail.id, cs)


def test_un_lot_ajoute_ensuite_ne_rouvre_pas_le_geste(session):
    """La plus ancienne entrée de la PERSONNE compte ; un autre locataire n'en hérite pas."""
    cs = conseil(session)

    def saisir(numero, prenom, entree):
        lot = _lot(session, numero)
        return arrivant_saisi(session, cs, lot, locataire_prenom=prenom, date_entree=entree)

    saisir("B-31", "Alice", date(2020, 1, 1))
    parking = saisir("B-431", "Alice", ARRIVEE)
    autre = saisir("B-32", "Paul", ARRIVEE)
    assert _servi(session, cs, parking.id).arrivee_ancienne
    assert not _servi(session, cs, autre.id).arrivee_ancienne


def test_un_membre_du_conseil_accueille_deux_locataires(session):
    """Sans compte, le membre du conseil est l'auteur : la garde ne se lit pas sur lui."""
    cs = conseil(session)
    un = arrivant_saisi(session, cs, _lot(session, "B-2"), locataire_nom="Exemple")
    deux = arrivant_saisi(session, cs, _lot(session, "B-3"), locataire_nom="Modèle")

    premiere, _, _ = _publier(session, un.id, cs)
    assert not _servi(session, cs, deux.id).bienvenue_publiee
    seconde, _, _ = _publier(session, deux.id, cs)

    assert premiere.auteur_id == seconde.auteur_id == cs.id
    assert premiere.id != seconde.id


def test_deux_clics_simultanes_ne_publient_qu_un_message():
    """Deux membres du conseil cliquent ensemble, sur deux lots de la même personne : le
    second attend le premier (`with_for_update`), puis il est refusé."""
    moteur = moteur_de_test()
    with Session(moteur) as s:
        cs = conseil(s)
        ids = [arrivant_saisi(s, cs, _lot(s, n)).id for n in ("B-10", "B-11")]
        cs_id = cs.id

    second_arrive = threading.Event()

    def second_clic():
        with Session(moteur) as s:
            membre, bail = s.get(Utilisateur, cs_id), s.get(LocationBail, ids[1])
            second_arrive.set()
            with pytest.raises(HTTPException) as refus:
                accueillir(s, bail, membre)
            return refus.value.status_code

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        accueillir(s, s.get(LocationBail, ids[0]), s.get(Utilisateur, cs_id))
        attente = fil.submit(second_clic)
        assert second_arrive.wait(5)
        with pytest.raises(TimeoutError):  # il attend : rien n'est encore validé
            attente.result(timeout=0.5)
        s.commit()
        assert attente.result(timeout=10) == 409
    with Session(moteur) as s:
        assert len(s.exec(select(Ticket)).all()) == 1


def test_un_bail_terminé_n_accueille_plus_personne(session):
    cs = conseil(session)
    bail = arrivant_saisi(session, cs, _lot(session, "B-4"))
    terminer_arrivant(bail.id, BailTerminer(), cs, session)
    with pytest.raises(HTTPException) as refus:
        _publier(session, bail.id, cs)
    assert refus.value.status_code == 409


def _inscrit(session, **champs):
    return compte(
        session,
        prefixe="loc",
        prenom="Alice",
        nom="Durand",
        statut=StatutUtilisateur.locataire,
        **champs,
    )


def test_le_locataire_inscrit_est_l_auteur_et_son_étage_ne_sort_pas(session):
    cs, bat = conseil(session), _batiment(session)
    loc = _inscrit(session, etage=2)
    bail = arrivant_saisi(session, cs, _lot(session, "B-5", bat), locataire_id=loc.id)

    annonce, _, _ = _publier(session, bail.id, cs)

    assert annonce.auteur_id == loc.id
    assert "étage" not in annonce.description


def _declarer(session, loc):
    return accueil_arrivant_me(
        AccueilArrivantBody(ancien_resident_inconnu=True), BackgroundTasks(), session, loc
    )


def test_l_annonce_du_locataire_éteint_le_geste_du_conseil(session):
    cs = conseil(session)
    loc = _inscrit(session)
    assert _declarer(session, loc)["annonce_publiee"]
    bail = arrivant_saisi(session, cs, _lot(session, "B-6"), locataire_id=loc.id)

    assert _servi(session, cs, bail.id).bienvenue_publiee
    with pytest.raises(HTTPException):
        _publier(session, bail.id, cs)


@pytest.mark.parametrize("prenom", [None, "Alice"])
@pytest.mark.parametrize("rattache", [True, False])
def test_accueilli_par_le_conseil_puis_inscrit_une_seule_annonce(session, rattache, prenom):
    """Que son bail lui soit déjà rattaché quand il déclare son arrivée, ou pas encore."""
    cs, bat = conseil(session), _batiment(session)
    #  Avec prénom : le nom complet le reconnaît. Sans : son nom et son bâtiment.
    bail = arrivant_saisi(session, cs, _lot(session, "B-7", bat), locataire_prenom=prenom)
    _publier(session, bail.id, cs)
    loc = _inscrit(session, batiment_id=bat.id)
    if rattache:
        objet = session.get(LocationBail, bail.id)
        rattacher_compte(objet, loc.id)
        session.add(objet)
        session.commit()

    assert not _declarer(session, loc)["annonce_publiee"]
    assert len(_annonces(session, "Durand") + _annonces(session, "DURAND")) == 1


@pytest.mark.parametrize("prenom,meme_batiment", [("Paul", True), (None, False)])
def test_un_autre_du_même_nom_garde_sa_propre_annonce(session, prenom, meme_batiment):
    """Un parent accueilli dans l'immeuble, ou un homonyme d'un autre bâtiment : le nom de
    famille seul ne fait pas la personne, et l'annonce du nouvel inscrit se publie."""
    cs, bat, autre = conseil(session), _batiment(session), _batiment(session, "4")
    bail = arrivant_saisi(session, cs, _lot(session, "B-12", bat), locataire_prenom=prenom)
    _publier(session, bail.id, cs)
    loc = _inscrit(session, batiment_id=(bat if meme_batiment else autre).id)
    assert _declarer(session, loc)["annonce_publiee"]


def _message_parti(taches) -> str:
    """Le texte que le groupe reçoit, composé comme le canal le compose."""
    (envoi,) = taches.tasks
    titre, contenu, urgente, perimetre, _photo, config, public, confidentiel = envoi.args
    return construire_message(
        titre, contenu, urgente, perimetre, config, public, confidentiel, **envoi.kwargs
    )


def test_le_lien_du_groupe_mène_aux_consignes(session):
    """#3969 : la fiche de l'actualité n'apprend rien de plus que le message. Et la même
    actualité, diffusée par la porte commune, garde le lien de sa fiche."""
    cs = conseil(session)
    _allumer_le_groupe(session)
    bail = arrivant_saisi(session, cs, _lot(session, "B-13"))
    annonce, _, taches = _publier(session, bail.id, cs, whatsapp=True)
    message = _message_parti(taches)
    assert f"{adresse_du_site()}/consignes?src=whatsapp" in message
    #  Ni la fiche de l'actualité, ni l'adresse de l'API, qui refuse sans session.
    assert "/tickets/" not in message and "/api/" not in message

    ordinaire = BackgroundTasks()
    diffuser_actualite(session, annonce, cs, ordinaire, whatsapp=True)
    assert f"/tickets/{annonce.id}?src=whatsapp" in _message_parti(ordinaire)


def test_rien_de_personnel_ne_sort_ni_au_fil_ni_au_groupe(session):
    cs, bat = conseil(session), _batiment(session)
    _allumer_le_groupe(session)
    lot = _lot(session, "LOT-77-TU", bat)
    bail = arrivant_saisi(session, cs, lot, locataire_prenom="Alice", **TUS_PAR_LE_MESSAGE)

    annonce, rendu, taches = _publier(session, bail.id, cs, whatsapp=True)

    assert rendu.whatsapp
    message = _message_parti(taches)
    #  Le message dit bien l'arrivée (le nom, le bâtiment)…
    assert "Alice" in message and "Bâtiment 3" in message
    #  … et rien d'autre : jugé sur le texte qui part, pas sur l'intention.
    for texte in (annonce.titre + annonce.description, message):
        for tu in (*TUS_PAR_LE_MESSAGE.values(), lot.numero):
            assert tu not in texte


def test_sans_la_case_rien_ne_part_au_groupe(session):
    cs = conseil(session)
    _allumer_le_groupe(session)
    bail = arrivant_saisi(session, cs, _lot(session, "B-8"))
    _, rendu, taches = _publier(session, bail.id, cs)
    assert (rendu.whatsapp, taches.tasks) == (False, [])


def test_diffusion_éteinte_l_actualité_se_publie_et_la_réponse_le_dit(session):
    cs = conseil(session)
    bail = arrivant_saisi(session, cs, _lot(session, "B-9"))
    annonce, rendu, taches = _publier(session, bail.id, cs, whatsapp=True)
    assert annonce.id and (rendu.whatsapp, taches.tasks) == (False, [])
