"""L'arrivée déclarée s'efface QUAND la politique de confidentialité le dit (#4130).

| La phrase | Le test |
|---|---|
| l'ancien copropriétaire part dès que la vente est enregistrée | `test_la_vente_efface_l_ancien…` |
| … que le lot est rattaché à votre compte, par quelque chemin que ce soit | `test_un_lot_rattache…` |
| … que le compte est refusé ; la date, les biens et le reste avec | `test_le_refus_efface_tout` |
| la date et les biens partent quand TOUS les biens sont traités | `test_le_dernier_bien_traite…` |
| au plus tard deux ans après la réponse | `test_deux_ans…` |
| … ou avec votre compte | `test_le_compte_supprime…` |
| la date ne reste que dans le bail ou la vente | `test_un_bail_traite_son_bien` |
| le nom d'interphone part avec la démarche, et reste dans son dossier | `test_la_demarche…` |
| le syndic ne reçoit que ce nom | idem |
| la société reste au compte | `test_la_societe_reste_au_compte` |
| rien n'est transféré sur la seule déclaration | `test_declarer_ne_rattache_rien` |
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlmodel import func, select

from app.models.arrivees import ArriveeBien, ArriveeDeclaree
from app.models.copropriete import NatureLot
from app.models.core import (
    ConfigSite,
    LocationBail,
    MembreCS,
    MembreSyndic,
    Notification,
    StatutUtilisateur,
    Ticket,
    TicketEvolution,
    TypeLien,
    UserLot,
)
from app.routers.admin.arrivants import AccueilArrivantBody, _declencher_accueil_arrivant
from app.routers.admin.comptes import CompteAction, traiter_compte
from app.utils import arrivee_declaree as arrivee
from app.utils import horloge
from app.utils.purge_arrivees import effacer_les_arrivees_echues
from app.utils.suppression_compte import supprimer_compte
from tests.aides_arrivee import ACHAT, ENTIERE, TRAITEE, declarer, lot_seul, reste
from tests.aides_base import session_fk_fixture  # noqa: F401
from tests.aides_horloge import il_y_a_jours
from tests.aides_location import conseil, rattacher_au_lot
from tests.aides_vente import BAILLEUR, LOCATAIRE, RESIDENT, compte_de, vendre

pytestmark = pytest.mark.usefixtures("heure_hostile")


@pytest.fixture()
def acheteur(session):
    compte = compte_de(session, "Nouveau", prenom="Zoé")
    declarer(session, compte, **ACHAT)
    assert reste(session, compte) == ENTIERE
    return compte


# ── Ce qui se garde ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "statut, garde",
    [
        (RESIDENT, {"emmenage", "achat", "ancien_coproprietaire", "nom_interphone"}),
        (BAILLEUR, {"achat", "ancien_coproprietaire"}),
        (LOCATAIRE, {"emmenage", "nom_interphone"}),
        (StatutUtilisateur.syndic, None),
        (StatutUtilisateur.aidant, None),
        (StatutUtilisateur.mandataire, None),
    ],
)
def test_un_profil_ne_garde_que_ses_questions(session, statut, garde):
    compte = compte_de(session, "Durand", statut)
    ligne = declarer(session, compte, **ACHAT, emmenage=True, nom_interphone="Durand Martin")
    if garde is None:
        assert ligne is None
        return
    champs = ("emmenage", "achat", "ancien_coproprietaire", "nom_interphone")
    assert {c for c in champs if getattr(ligne, c) is not None} == garde


def test_non_ne_garde_pas_la_suite(session):
    compte = compte_de(session, "Durand")
    ligne = declarer(session, compte, **{**ACHAT, "achat": False}, emmenage=False)
    assert (ligne.achat, ligne.date_arrivee, ligne.ancien_coproprietaire) == (False, None, None)
    assert compte.demarche_arrivant == "deja_resident"
    #  « Oui » ensuite : la démarche redevient proposée, elle n'est pas envoyée.
    declarer(session, compte, emmenage=True)
    assert compte.demarche_arrivant is None


def test_une_date_a_venir_passe_pas_une_date_absurde(session):
    compte = compte_de(session, "Durand", LOCATAIRE)
    demain = horloge.aujourd_hui() + timedelta(days=60)
    assert declarer(session, compte, emmenage=True, date_arrivee=demain).date_arrivee == demain
    for absurde in ("0202-12-01", "2202-12-01"):
        with pytest.raises(HTTPException) as refus:
            declarer(session, compte, emmenage=True, date_arrivee=absurde)
        assert refus.value.status_code == 422


def test_corriger_garde_la_premiere_date_et_les_biens_traites(session, acheteur):
    ligne = arrivee.arrivee_de(session, acheteur.id)
    ligne.donnee_le = donnee = il_y_a_jours(300)
    arrivee.traiter(session, ligne, arrivee.biens_de(session, ligne)[0].id)
    session.commit()
    declarer(session, acheteur, **{**ACHAT, "ancien_coproprietaire": "Ancien Paul"})
    ligne = arrivee.arrivee_de(session, acheteur.id)
    assert ligne.donnee_le == donnee
    assert [b.traite_le is not None for b in arrivee.biens_de(session, ligne)] == [True, False]


def test_declarer_ne_rattache_rien(session, acheteur):
    assert session.exec(select(func.count(UserLot.id))).one() == 0


# ── Ce qui s'efface ───────────────────────────────────────────────────────────


def test_la_vente_efface_l_ancien_et_traite_son_bien(session, acheteur):
    logement = lot_seul(session, "12")
    cave = lot_seul(session, "40", NatureLot.cave)
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    for lot in (logement, cave):
        rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    vendre(session, [logement], [vendeur], [acheteur])
    assert reste(session, acheteur) == {**ENTIERE, "ancien": None}
    vendre(session, [cave], [vendeur], [acheteur])
    assert reste(session, acheteur) == TRAITEE


def test_une_vente_efface_l_ancien_meme_si_le_lien_etait_la(session):
    lot = lot_seul(session, "12")
    deja, vendeur = compte_de(session, "Nouveau"), compte_de(session, "Ancien", BAILLEUR)
    declarer(session, deja, **ACHAT)
    session.add(UserLot(user_id=deja.id, lot_id=lot.id, type_lien=TypeLien.locataire))
    session.commit()
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    assert reste(session, deja)["ancien"] == "Ancien Luc"
    vendre(session, [lot], [vendeur], [deja])
    assert reste(session, deja)["ancien"] is None


def test_un_lot_rattache_efface_l_ancien_et_rien_d_autre(session, acheteur):
    """La règle vit sous `flush` : import, appariement, société, copie… passent tous par là."""
    lot = lot_seul(session, "12")
    lien = UserLot(user_id=acheteur.id, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=False)
    session.add(lien)
    session.commit()
    assert reste(session, acheteur) == ENTIERE
    lien.actif = True
    session.add(lien)
    session.commit()
    assert reste(session, acheteur) == {**ENTIERE, "ancien": None}
    #  Redonné ensuite, il ne se garde plus.
    declarer(session, acheteur, **ACHAT)
    assert reste(session, acheteur)["ancien"] is None


def test_un_bail_traite_son_bien(session):
    locataire = compte_de(session, "Durand", LOCATAIRE)
    reponses = {"emmenage": True, "date_arrivee": "2026-12-01"}
    biens = [{"nature": "logement"}, {"nature": "parking", "numero": "50"}]
    declarer(session, locataire, **reponses, biens=biens)
    logement, autre = lot_seul(session, "12"), lot_seul(session, "490", NatureLot.parking)
    session.add(LocationBail(lot_id=autre.id, locataire_id=locataire.id))
    session.commit()
    #  Une autre place que celle qu'il a dite : le conseil tranche.
    assert reste(session, locataire)["biens"] == 2
    autre.numero_usage = "50"
    session.add_all([autre, LocationBail(lot_id=logement.id, locataire_id=locataire.id)])
    session.commit()
    assert reste(session, locataire)["traitee"] is False
    session.add(LocationBail(lot_id=autre.id, locataire_id=locataire.id))
    session.commit()
    assert reste(session, locataire) == TRAITEE


def test_sans_bien_declare_le_premier_bail_traite_tout(session):
    locataire = compte_de(session, "Durand", LOCATAIRE)
    declarer(session, locataire, emmenage=True, date_arrivee="2026-12-01")
    session.add(LocationBail(lot_id=lot_seul(session, "12").id, locataire_id=locataire.id))
    session.commit()
    assert reste(session, locataire) == TRAITEE


def test_le_dernier_bien_traite_efface_la_date_et_les_biens(session, acheteur):
    ligne = arrivee.arrivee_de(session, acheteur.id)
    premier, second = arrivee.biens_de(session, ligne)
    arrivee.traiter(session, ligne, premier.id)
    session.commit()
    assert reste(session, acheteur) == ENTIERE
    arrivee.traiter(session, arrivee.arrivee_de(session, acheteur.id), second.id)
    session.commit()
    assert reste(session, acheteur) == TRAITEE


def test_le_refus_efface_tout(session, courriels):
    compte = compte_de(session, "Durand", actif=False)
    declarer(session, compte, **ACHAT, emmenage=True, nom_interphone="Durand Martin")
    acteur = conseil(session)
    traiter_compte(compte.id, CompteAction(action="refuser"), BackgroundTasks(), session, acteur)
    assert reste(session, compte) is None
    assert session.exec(select(func.count(ArriveeBien.id))).one() == 0


def test_deux_ans_apres_il_ne_reste_rien(session, acheteur):
    recent = compte_de(session, "Durand")
    declarer(session, recent, **ACHAT)
    ligne = arrivee.arrivee_de(session, acheteur.id)
    ligne.donnee_le = il_y_a_jours(2 * 365 - 1)
    session.add(ligne)
    session.commit()
    assert effacer_les_arrivees_echues(session) == 1
    assert reste(session, acheteur) is None
    assert reste(session, recent) == ENTIERE
    assert session.exec(select(func.count(ArriveeBien.id))).one() == 2
    session.refresh(acheteur)
    assert acheteur.demarche_arrivant == "deja_resident"


def test_le_compte_supprime_emporte_ses_reponses(session_fk):
    compte = compte_de(session_fk, "Durand")
    declarer(session_fk, compte, **ACHAT)
    supprimer_compte(session_fk, compte.id)
    session_fk.commit()
    for table in (ArriveeDeclaree, ArriveeBien):
        assert session_fk.exec(select(func.count(table.id))).one() == 0


def test_la_societe_reste_au_compte(session, acheteur):
    declarer(session, acheteur, **ACHAT, societe="SCI Martin")
    declarer(session, acheteur, **ACHAT)  # absente : inchangée
    arrivee.effacer_tout(session, acheteur.id)
    session.commit()
    assert acheteur.societe == "SCI Martin"
    declarer(session, acheteur, **ACHAT, societe="")
    assert acheteur.societe is None


# ── Le nom pour l'interphone ──────────────────────────────────────────────────


@pytest.fixture()
def courriels(monkeypatch):
    envois = []
    monkeypatch.setattr(BackgroundTasks, "add_task", lambda _s, _f, *_a, **k: envois.append(k))
    return envois


def _accueillir(session, compte, **corps):
    _declencher_accueil_arrivant(
        compte, AccueilArrivantBody(**corps), BackgroundTasks(), session, allow_repeat=True
    )


def test_la_demarche_emporte_le_nom_dans_son_dossier_et_nulle_part_ailleurs(session, courriels):
    membre = compte_de(session, "Dupont", roles="conseil_syndical")
    compte = compte_de(session, "Durand", LOCATAIRE, prenom="Zoé", batiment_id=1)
    session.add(MembreCS(genre="Mme", user_id=membre.id, nom="Dupont", prenom="Luc", batiment_id=1))
    session.add(
        MembreSyndic(
            genre="Mr", nom="Martin", prenom="Luc", email="syndic@exemple.test", est_principal=True
        )
    )
    declarer(session, compte, emmenage=True, nom_interphone="Famille Dupond & fils")
    _accueillir(session, compte)

    assert arrivee.nom_a_inscrire(session, compte.id) is None
    roles = {c["context"]["role_destinataire"]: c["context"]["nom_complet"] for c in courriels}
    assert roles.pop("syndic") == "Famille Dupond & fils"
    assert roles and not any("Dupond" in nom for nom in roles.values())
    dossier = session.exec(select(Ticket).where(Ticket.saisi_pour_user_id == compte.id)).one()
    assert "Famille Dupond &amp; fils" in dossier.description
    #  Ni la notification au conseil, ni l'annonce aux voisins.
    ailleurs = [n.titre + n.corps for n in session.exec(select(Notification))]
    autres = select(Ticket).where(Ticket.id != dossier.id)
    ailleurs += [str(t.model_dump()) for t in session.exec(autres)]
    assert any("Il est écrit dans son dossier" in texte for texte in ailleurs)
    assert not any("Dupond" in texte for texte in ailleurs)

    #  Relancée, la démarche redit ce nom ; un autre s'ajoute à la suite du dossier.
    courriels.clear()
    _accueillir(session, compte)
    _accueillir(session, compte, nom_interphone="Durand Martin")
    syndic = [c["context"] for c in courriels if c["context"]["role_destinataire"] == "syndic"]
    assert [c["nom_complet"] for c in syndic] == ["Famille Dupond & fils", "Durand Martin"]
    suites = session.exec(select(TicketEvolution.contenu)).all()
    assert len(suites) == 1 and "Durand Martin" in suites[0]


@pytest.mark.parametrize("batiment, attendus", [(None, {"gestion"}), (1, {"gestion", "du_1"})])
def test_l_accueil_n_ecrit_qu_aux_membres_notifies(session, courriels, batiment, attendus):
    """Sans bâtiment connu, le gestionnaire du site seul : jamais tout le conseil (#848)."""
    membres = {
        "gestion": compte_de(session, "Dupont", roles="conseil_syndical,admin"),
        "du_1": compte_de(session, "Martin", roles="conseil_syndical"),
        "du_2": compte_de(session, "Durand", roles="conseil_syndical"),
    }
    for (_, membre), siege in zip(membres.items(), (2, 1, 2), strict=True):
        session.add(
            MembreCS(
                genre="Mme", user_id=membre.id, nom=membre.nom, prenom="Luc", batiment_id=siege
            )
        )
    session.add(ConfigSite(cle="site_manager_user_id", valeur=str(membres["gestion"].id)))
    session.commit()
    arrivant = compte_de(session, "Nouveau", LOCATAIRE, prenom="Zoé", batiment_id=batiment)
    _accueillir(session, arrivant)

    ecrits = {c["destinataire_id"] for c in courriels if c["context"]["role_destinataire"] == "cs"}
    notifies = {
        n.destinataire_id for n in session.exec(select(Notification)) if "interphone" in n.titre
    }
    assert ecrits == notifies == {membres[m].id for m in attendus}
