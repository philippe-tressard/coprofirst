"""Un compte que plus rien ne rattache se ferme trente jours après — ou reste ouvert (#4132)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlmodel import Session, select

from app.models.appareils import Appareil
from app.models.bailleur import LocationBail, StatutBail
from app.models.core import Mandat, Notification, StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.models.departs import DepartCompte
from app.models.gouvernance import MembreCS, MembreSyndic
from app.models.reglages import ConfigSite
from app.models.roles import ROLE_OPERATEUR, RoleUtilisateur
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_depart import DATE_AU_JOURNAL
from app.utils import fin_de_bail, horloge, taches
from app.utils.depart_compte import message, regles
from app.utils.depart_compte.tache import ID_TACHE, fermer_les_comptes_partis
from app.utils.textes_legaux.identite import CLE_CONTACT
from tests.aides_base import compte
from tests.aides_doubles import faux_smtp  # noqa: F401 — la fixture
from tests.aides_envois import poser_modele, rendre
from tests.aides_horloge import il_y_a_jours
from tests.aides_location import conseil, lot_neuf, rattacher_au_lot
from tests.aides_vente import vendre, vente_enregistree

pytestmark = pytest.mark.usefixtures("heure_hostile")

LOCATAIRE = StatutUtilisateur.locataire


@pytest.fixture()
def envois():
    """Les messages partis : (compte, jour annoncé)."""
    return []


@pytest.fixture()
def confirmations():
    """Les confirmations du jour venu : (compte, jour, le compte est-il déjà fermé en base)."""
    return []


@pytest.fixture()
def passer(session, envois, confirmations):
    def _passer(parti: bool = True) -> dict:
        def envoyer(_session, qui, le: date, ferme: bool) -> bool:
            if ferme:
                session.rollback()  # ne reste que ce qui est enregistré
                confirmations.append((qui.id, le, not qui.actif))
            elif parti:
                envois.append((qui.id, le))
            return parti

        return fermer_les_comptes_partis(session, envoyer)

    return _passer


def _jour(jours: int) -> date:
    return horloge.aujourd_hui() - timedelta(days=jours)


def _parti(session: Session, jours: int, **champs) -> Utilisateur:
    """Un ancien locataire, sorti il y a `jours` jours."""
    qui = compte(
        session, **{"nom": "Ancien", "prenom": "Luc", "statut": LOCATAIRE, "actif": True, **champs}
    )
    session.add(
        LocationBail(
            lot_id=lot_neuf(session, str(100 + qui.id)).id,
            locataire_id=qui.id,
            date_entree=_jour(jours + 400),
            date_sortie_reelle=_jour(jours),
            statut=StatutBail.termine,
        )
    )
    session.commit()
    return qui


def _membre(session) -> Utilisateur:
    """Un membre du conseil, tel que l'annuaire le connaît : celui que la cloche joint."""
    membre = conseil(session)
    session.add(MembreCS(genre="Mr", prenom="Paul", nom="Durand", user_id=membre.id))
    session.commit()
    return membre


def _ligne(session, qui) -> DepartCompte | None:
    return session.exec(select(DepartCompte).where(DepartCompte.utilisateur_id == qui.id)).first()


def _prevenu_il_y_a(session, qui, jours: int) -> None:
    ligne = _ligne(session, qui)
    ligne.prevenu_le = il_y_a_jours(jours)
    session.add(ligne)
    session.commit()


def _titres(session, qui) -> list[str]:
    lues = select(Notification).where(Notification.destinataire_id == qui.id)
    return [n.titre for n in session.exec(lues.order_by(Notification.id)).all()]


@pytest.mark.parametrize("sorti, annonce", [(0, 30), (10, 30), (700, 30)])
def test_la_premiere_nuit_previent_et_ne_ferme_personne(session, passer, envois, sorti, annonce):
    qui = _parti(session, sorti)
    assert passer() == {"prevenus": 1, "echecs_envoi": 0, "fermes": 0, "suspendus": 0}
    assert envois == [(qui.id, horloge.aujourd_hui() + timedelta(days=annonce))]
    assert qui.actif and _titres(session, qui) == ["Votre compte sera fermé"]
    assert passer()["prevenus"] == 0 and len(envois) == 1


def test_il_se_ferme_trente_jours_apres_le_message(session, passer, caplog):
    qui = _parti(session, 45)
    session.add(Appareil(utilisateur_id=qui.id, jeton="j", abonnement="a"))
    passer()
    _prevenu_il_y_a(session, qui, 29)
    assert passer()["fermes"] == 0 and qui.actif
    _prevenu_il_y_a(session, qui, 31)
    assert passer()["fermes"] == 1
    session.refresh(qui)
    assert not qui.actif and qui.compte_ferme_le and _ligne(session, qui).ferme_le
    assert not session.exec(select(Appareil)).all()
    #  La politique le dit (`DATE_AU_JOURNAL`) : l'identifiant, la date du départ, jamais un nom.
    (ligne,) = [m for m in caplog.messages if "compte_desactive" in m]
    assert f"départ du {_jour(45).isoformat()}" in ligne and str(qui.id) in ligne
    assert DATE_AU_JOURNAL in DEFAULT_LEGAL["politique_confidentialite"]
    assert "Ancien" not in caplog.text
    assert passer()["fermes"] == 0


def test_le_jour_venu_un_courriel_confirme_la_fermeture_une_fois(
    session, passer, envois, confirmations
):
    """L'annonce ne suffit pas : le jour J, rien ne disait à la personne que c'était fait (#4330)."""
    partis = [_parti(session, 45), _parti(session, 50)]
    passer()
    assert confirmations == []
    for qui in partis:
        _prevenu_il_y_a(session, qui, 31)
    assert passer()["fermes"] == 2
    #  Enregistrée d'abord, confirmée ensuite ; pas de cloche, elle ne s'ouvrirait plus.
    jour = horloge.aujourd_hui()
    assert sorted(confirmations) == sorted((qui.id, jour, True) for qui in partis)
    assert all(_titres(session, qui) == ["Votre compte sera fermé"] for qui in partis)
    passer()
    assert len(confirmations) == 2 and len(envois) == 2


def test_l_autre_serveur_ne_confirme_pas_une_seconde_fois(session, passer):
    """Bascule le même jour : le nœud qui prend la main relit la base, dans une session neuve."""
    qui = _parti(session, 45)
    passer()
    _prevenu_il_y_a(session, qui, 31)
    assert passer()["fermes"] == 1
    partis = []
    with Session(session.get_bind()) as autre_noeud:
        rendu = fermer_les_comptes_partis(autre_noeud, lambda *envoi: bool(partis.append(envoi)))
    assert rendu == {"prevenus": 0, "echecs_envoi": 0, "fermes": 0, "suspendus": 0}
    assert partis == []


@pytest.mark.parametrize("suivi", [True, False], ids=["par la tâche", "par l'administration"])
def test_un_compte_deja_ferme_ne_recoit_rien_apres_coup(
    session, passer, envois, confirmations, suivi
):
    """Fermé avant que la confirmation existe (#4330) : elle ne part pas en rattrapage."""
    qui = _parti(session, 90, actif=False)
    if suivi:
        hier = il_y_a_jours(1)
        session.add(
            DepartCompte(
                utilisateur_id=qui.id,
                depart_le=_jour(90),
                prevenu_le=il_y_a_jours(40),
                ferme_le=hier,
            )
        )
        session.commit()
    assert passer()["fermes"] == 0
    assert confirmations == [] and envois == []


def test_une_confirmation_non_partie_ne_rouvre_rien(session, passer, caplog):
    qui = _parti(session, 45)
    passer()
    _prevenu_il_y_a(session, qui, 31)
    assert passer(parti=False)["fermes"] == 1
    session.refresh(qui)
    assert not qui.actif and _ligne(session, qui).ferme_le
    assert f"Fermeture du compte {qui.id} non confirmée" in caplog.text


def test_sans_message_parti_le_compte_reste_ouvert_et_le_conseil_le_sait_une_fois(session, passer):
    membre, autres = _membre(session), [_parti(session, 700), _parti(session, 700)]
    assert passer(parti=False)["echecs_envoi"] == 2
    assert passer(parti=False)["echecs_envoi"] == 2
    assert _titres(session, membre) == ["Un message de départ n'est pas parti"]
    assert all(qui.actif and not _titres(session, qui) for qui in autres)
    assert passer()["prevenus"] == 2


def test_le_geste_terminer_suffit_a_faire_partir_le_locataire(session, passer):
    """Le chemin réel : lien de lot et bail, puis « Terminer ». D'avance, il ne part qu'à son jour."""
    qui = compte(session, nom="Ancien", prenom="Luc", statut=LOCATAIRE)
    lot, membre = lot_neuf(session, "9"), conseil(session)
    rattacher_au_lot(session, qui, lot, TypeLien.locataire)
    bail = LocationBail(lot_id=lot.id, locataire_id=qui.id, date_entree=_jour(400))
    session.add(bail)
    session.commit()

    fin_de_bail.mettre_fin(session, bail, _jour(-20), membre)
    session.commit()
    assert passer()["prevenus"] == 0 and _ligne(session, qui) is None

    fin_de_bail.mettre_fin(session, bail, _jour(1), membre)
    session.commit()
    assert passer()["prevenus"] == 1
    assert _ligne(session, qui).depart_le == _jour(1)


def _lot(s, qui):
    s.add(UserLot(user_id=qui.id, lot_id=lot_neuf(s, "9").id, type_lien=TypeLien.locataire))


def _bail(champ, statut):
    def poser(s, qui):
        s.add(
            LocationBail(
                lot_id=lot_neuf(s, "9").id, date_entree=_jour(1), statut=statut, **{champ: qui.id}
            )
        )

    return poser


def _delegation(champ, statut):
    def poser(s, qui):
        autre = compte(s, nom="Martin", prenom="Zoé")
        roles = {"aidant_id": autre.id, "mandant_id": autre.id, champ: qui.id}
        s.add(Delegation(statut=statut, date_debut=_jour(3), **roles))

    return poser


def _mandat(s, qui):
    autre = compte(s, nom="Martin", prenom="Zoé")
    lot = lot_neuf(s, "9")
    s.add(Mandat(mandataire_id=qui.id, bailleur_id=autre.id, lot_id=lot.id))


def _annuaire(modele):
    def poser(s, qui):
        s.add(modele(genre="Mr", prenom="Luc", nom="Ancien", user_id=qui.id))

    return poser


def _champs(**champs):
    def poser(_s, qui):
        for nom, valeur in champs.items():
            setattr(qui, nom, valeur)

    return poser


RATTACHEMENTS = {
    "un lot": _lot,
    "un bail": _bail("locataire_id", StatutBail.actif),
    "un préavis": _bail("locataire_id", StatutBail.en_cours_sortie),
    "un bail donné": _bail("bailleur_id", StatutBail.actif),
    "un mandat": _mandat,
    "une délégation": _delegation("aidant_id", StatutDelegation.active),
    "une délégation en attente": _delegation("mandant_id", StatutDelegation.en_attente),
    "le conseil": _champs(roles_json=RoleUtilisateur.conseil_syndical.value),
    "l'administration": _champs(roles_json=RoleUtilisateur.admin.value),
    "l'exploitation": _champs(roles_json=ROLE_OPERATEUR),
    "le syndic": _champs(statut=StatutUtilisateur.syndic),
    "un compte technique": _champs(statut=StatutUtilisateur.admin_technique),
    "l'annuaire du conseil": _annuaire(MembreCS),
    "l'annuaire du syndic": _annuaire(MembreSyndic),
}


@pytest.mark.parametrize("quoi", RATTACHEMENTS)
def test_ce_qui_rattache_encore_garde_le_compte_et_annule_la_fermeture(
    session, passer, envois, quoi
):
    qui = _parti(session, 60)
    passer()
    _prevenu_il_y_a(session, qui, 40)
    RATTACHEMENTS[quoi](session, qui)
    session.commit()
    assert passer()["fermes"] == 0
    assert qui.actif and _ligne(session, qui) is None
    assert _titres(session, qui)[-1] == "Votre compte reste ouvert"
    assert passer()["prevenus"] == 0 and len(envois) == 1


def test_le_vendeur_part_et_la_vente_annulee_le_garde(session, passer):
    lot, vendeur = lot_neuf(session, "14"), compte(session, nom="Ancien", prenom="Luc")
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    vente = vendre(session, [lot], [vendeur], [("Nouveau", "Zoé")])
    assert passer()["prevenus"] == 1
    vente.annulee_le = horloge.maintenant()
    session.add(vente)
    session.commit()
    passer()
    assert _ligne(session, vendeur) is None


def test_l_acheteur_n_est_pas_parti(session):
    lot, acheteur = lot_neuf(session, "14"), compte(session, nom="Nouveau", prenom="Zoé")
    vente_enregistree(session, [lot], acheteurs=[acheteur])
    assert regles.departs(session) == {}


def test_un_compte_sans_depart_enregistre_n_est_ni_prevenu_ni_ferme(session, passer):
    qui = compte(session, nom="Durand", prenom="Paul", statut=LOCATAIRE)
    assert passer()["prevenus"] == 0 and _ligne(session, qui) is None


def test_une_date_corrigee_s_annonce_de_nouveau(session, passer, envois):
    qui = _parti(session, 60)
    passer()
    _prevenu_il_y_a(session, qui, 40)
    bail = session.exec(select(LocationBail).where(LocationBail.locataire_id == qui.id)).one()
    bail.date_sortie_reelle = _jour(5)
    session.commit()
    assert passer()["fermes"] == 0 and qui.actif and len(envois) == 2


def test_un_compte_rouvert_repart_de_zero(session, passer, envois):
    qui = _parti(session, 60)
    passer()
    _prevenu_il_y_a(session, qui, 31)
    passer()
    qui.actif = True
    session.commit()
    assert passer() == {"prevenus": 1, "echecs_envoi": 0, "fermes": 0, "suspendus": 0}
    assert qui.actif and len(envois) == 2


def test_les_messages_s_echelonnent_les_departs_recents_d_abord(session, passer, envois):
    partis = [_parti(session, jours) for jours in (500, 3, 90, 40)]
    assert passer()["prevenus"] == regles.MESSAGES_PAR_PASSAGE
    assert [qui for qui, _ in envois] == [partis[i].id for i in (1, 3, 2)]
    assert passer()["prevenus"] == 1


def test_trop_de_fermetures_le_meme_jour_n_en_font_aucune(session, passer, monkeypatch):
    membre = _membre(session)
    monkeypatch.setattr(regles, "FERMETURES_MAX", 1)
    partis = [_parti(session, 60) for _ in range(2)]
    passer()
    for qui in partis:
        _prevenu_il_y_a(session, qui, 31)
    rendu = passer()
    assert (rendu["fermes"], rendu["suspendus"]) == (0, 2) and all(q.actif for q in partis)
    assert _titres(session, membre) == ["Fermeture des comptes suspendue"]


def test_la_tache_ne_leve_jamais(session):
    def echouer(*_):
        raise RuntimeError("SMTP")

    qui = _parti(session, 60)
    assert fermer_les_comptes_partis(session, echouer)["echecs_envoi"] == 1
    assert qui.actif


def test_elle_est_permanente_et_absente_de_la_demo():
    assert ID_TACHE in taches.TACHES_PERMANENTES and ID_TACHE in taches.TACHES_HORS_DEMO


@pytest.mark.parametrize("fermee", [False, True])
def test_le_courriel_dit_le_jour_et_jamais_le_motif(fermee):
    contexte = {
        "destinataire": {"prenom": "Luc", "nom": "Ancien"},
        "date_fermeture": "31 mars 2027",
        "fermee": fermee,
        "contact": "contact@exemple.test",
    }
    objet, rendu = rendre("compte_fermeture_depart", contexte)
    assert objet.startswith("Votre compte " + ("est fermé" if fermee else "se ferme le 31 mars"))
    assert "31 mars 2027" in rendu and "Écrivez à contact@exemple.test" in rendu
    assert ("Vous pouvez lui demander pourquoi" in rendu) is fermee
    assert ("exporter vos données" in rendu) is not fermee


@pytest.mark.parametrize("contact", ["contact@exemple.test", ""])
def test_la_confirmation_dit_le_jour_et_n_accuse_pas_le_conseil(contact):
    contexte = {
        "destinataire": {"prenom": "Luc", "nom": "Ancien"},
        "date_fermeture": "31 mars 2027",
        "contact": contact,
    }
    objet, rendu = rendre("compte_ferme_echeance", contexte)
    assert objet.startswith("Votre compte est fermé")
    assert "31 mars 2027" in rendu and "Comme annoncé" in rendu
    assert "conseil syndical a fermé" not in rendu
    assert ("Écrivez à contact@exemple.test" in rendu) is bool(contact)
    assert ("Dites-le au conseil syndical" in rendu) is (not contact)


def test_le_facteur_rend_ce_que_le_moteur_a_fait(session, monkeypatch):
    async def refuser(**_):
        return False

    monkeypatch.setattr("app.utils.email.send_email", refuser)
    qui = _parti(session, 3)
    for ferme in (False, True):
        assert message.envoyer_le_courriel(session, qui, horloge.aujourd_hui(), ferme) is False


def test_le_courriel_donne_l_adresse_que_la_politique_donne(session, monkeypatch):
    """La personne perd l'accès : sans adresse, « demander pourquoi » n'a pas de chemin."""
    recus = []

    async def envoyer(**envoi):
        recus.append(envoi)
        return True

    monkeypatch.setattr("app.utils.email.send_email", envoyer)
    session.add(ConfigSite(cle=CLE_CONTACT, valeur="contact@exemple.test"))
    qui = _parti(session, 3)
    for ferme in (False, True):
        assert message.envoyer_le_courriel(session, qui, horloge.aujourd_hui(), ferme)
    assert [r["code"] for r in recus] == ["compte_fermeture_depart", "compte_ferme_echeance"]
    assert {r["context"]["contact"] for r in recus} == {"contact@exemple.test"}


def test_la_confirmation_part_vraiment_a_un_compte_ferme_et_dans_sa_langue(session, faux_smtp):
    """Par le moteur réel : le compte vient d'être désactivé, l'adresse seule dit sa langue."""
    poser_modele(session, "compte_ferme_echeance")
    qui = _parti(session, 45, langue="en", email="ancien@example.com")
    ligne = DepartCompte(utilisateur_id=qui.id, depart_le=_jour(45), prevenu_le=il_y_a_jours(31))
    session.add(ligne)
    session.commit()
    assert fermer_les_comptes_partis(session)["fermes"] == 1
    session.refresh(qui)
    (courriel,) = faux_smtp
    assert not qui.actif and courriel.subject.startswith("Your account is closed")


def test_la_cloche_parle_la_langue_de_la_personne(session, passer):
    qui = _parti(session, 3, langue="en")
    passer()
    note = session.exec(select(Notification).where(Notification.destinataire_id == qui.id)).one()
    assert note.titre == "Your account will be closed"
    assert note.corps.startswith("Nothing links you") and "votre compte" not in note.corps
