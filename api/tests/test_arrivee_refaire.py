"""Ce qui rouvre une arrivée déclarée, et ce qui n'y touche pas (#4130) : un bail supprimé ou
corrigé, une vente annulée, quand il en reste un autre — et la réponse qui arrive après."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.models.bailleur import StatutBail
from app.models.copropriete import NatureLot
from app.models.core import LocationBail, TypeLien
from app.utils import arrivee_declaree as arrivee
from app.utils.horloge import aujourd_hui
from app.utils.locataire_du_bail import rattacher_compte
from app.utils.vente_annulation import annuler
from tests.aides_arrivee import ACHAT, declarer, lot_seul, reste
from tests.aides_location import rattacher_au_lot
from tests.aides_vente import BAILLEUR, LOCATAIRE, compte_de, vendre

pytestmark = pytest.mark.usefixtures("heure_hostile")

LOGEMENT = {"nature": "logement"}


def _bail(session, compte, lot, **champs) -> LocationBail:
    session.add(bail := LocationBail(lot_id=lot.id, locataire_id=compte.id, **champs))
    session.commit()
    return bail


def _supprimer(session, bail) -> None:
    session.delete(bail)
    session.commit()


def _traites(session, compte) -> list[bool]:
    ligne = arrivee.arrivee_de(session, compte.id)
    return [b.traite_le is not None for b in arrivee.biens_de(session, ligne)]


def _a_vendre(session, *numeros):
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    lots = [lot_seul(session, n) for n in numeros]
    for lot in lots:
        rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    return vendeur, lots


@pytest.mark.parametrize("termine", [True, False])
def test_supprimer_un_autre_bail_ne_rouvre_rien(session, termine):
    """L'ancien bail terminé, ou le doublon du bon : celui qui règle l'arrivée est toujours là."""
    compte = compte_de(session, "Durand", LOCATAIRE)
    statut = {"statut": StatutBail.termine} if termine else {}
    vieux = _bail(session, compte, lot_seul(session, "12"), date_entree=date(2024, 1, 1), **statut)
    declarer(session, compte, emmenage=True, date_arrivee="2026-12-01", biens=[LOGEMENT])
    _bail(session, compte, lot_seul(session, "15"))
    assert reste(session, compte)["traitee"] is True
    _supprimer(session, vieux)
    assert reste(session, compte)["traitee"] is True


def test_un_bien_reste_regle_par_l_autre_bail(session):
    compte = compte_de(session, "Durand", LOCATAIRE)
    premier = _bail(session, compte, lot_seul(session, "12"), date_entree=date(2024, 1, 1))
    biens = [LOGEMENT, {"nature": "cave"}]
    declarer(session, compte, emmenage=True, date_arrivee="2026-12-01", biens=biens)
    second = _bail(session, compte, lot_seul(session, "15"))
    assert _traites(session, compte) == [True, False]
    _supprimer(session, premier)
    assert _traites(session, compte) == [True, False]
    _supprimer(session, second)
    assert _traites(session, compte) == [False, False]


def test_deux_baux_supprimes_ensemble_rouvrent(session):
    compte = compte_de(session, "Durand", LOCATAIRE)
    declarer(session, compte, emmenage=True, biens=[LOGEMENT])
    baux = [_bail(session, compte, lot_seul(session, n)) for n in ("12", "15")]
    assert reste(session, compte)["traitee"] is True
    for bail in baux:
        session.delete(bail)
    session.commit()
    assert reste(session, compte)["traitee"] is False


def test_un_bail_corrige_vers_un_autre_compte_rouvre_le_premier(session):
    premier, second = (compte_de(session, nom, LOCATAIRE) for nom in ("Durand", "Petit"))
    for compte in (premier, second):
        declarer(session, compte, emmenage=True, biens=[LOGEMENT])
    bail = _bail(session, premier, lot_seul(session, "12"))
    rattacher_compte(bail, second.id)
    session.commit()
    assert reste(session, premier)["traitee"] is False
    assert reste(session, second)["traitee"] is True


def test_l_ancien_bail_d_un_acheteur_ne_rouvre_pas_son_achat(session):
    compte = compte_de(session, "Nouveau", LOCATAIRE)
    vendeur, (lot,) = _a_vendre(session, "12")
    vieux = _bail(session, compte, lot_seul(session, "15"), statut=StatutBail.termine)
    en_cours = _bail(session, compte, lot_seul(session, "16"))
    vente = vendre(session, [lot], [vendeur], [compte])
    declarer(session, compte, achat=True, date_arrivee=str(vente.date_vente))
    assert reste(session, compte)["traitee"] is True
    for bail in (vieux, en_cours):
        _supprimer(session, bail)
        assert reste(session, compte)["traitee"] is True


def test_la_vente_annulee_ne_rouvre_que_la_sienne(session):
    compte = compte_de(session, "Nouveau")
    vendeur, (premier, second) = _a_vendre(session, "40", "12")
    premiere = vendre(session, [premier], [vendeur], [compte])
    declarer(session, compte, achat=True, date_arrivee="2026-12-01", biens=ACHAT["biens"][:1])
    seconde = vendre(session, [second], [vendeur], [compte])
    assert reste(session, compte)["traitee"] is True
    annuler(session, premiere, vendeur)
    session.commit()
    assert reste(session, compte)["traitee"] is True
    annuler(session, seconde, vendeur)
    session.commit()
    assert reste(session, compte)["traitee"] is False


def test_l_achat_annule_d_un_locataire_laisse_son_bail_regle(session):
    compte = compte_de(session, "Nouveau", LOCATAIRE)
    vendeur, (cave,) = _a_vendre(session, "40")
    declarer(session, compte, emmenage=True, biens=[LOGEMENT])
    _bail(session, compte, lot_seul(session, "12"))
    vente = vendre(session, [cave], [vendeur], [compte])
    annuler(session, vente, vendeur)
    session.commit()
    assert compte.statut == LOCATAIRE
    assert reste(session, compte)["traitee"] is True


def test_une_vente_faite_par_erreur_a_un_locataire_rouvre_son_arrivee(session):
    compte = compte_de(session, "Nouveau", LOCATAIRE)
    vendeur, (lot,) = _a_vendre(session, "12")
    declarer(session, compte, emmenage=True, biens=[LOGEMENT])
    vente = vendre(session, [lot], [vendeur], [compte])
    arrivee.traiter(session, arrivee.arrivee_de(session, compte.id))
    annuler(session, vente, vendeur)
    session.commit()
    assert reste(session, compte)["traitee"] is False


def test_un_achat_plus_ancien_ne_regle_pas_celui_qu_on_annule(session):
    compte = compte_de(session, "Nouveau")
    vendeur, (ancien, neuf) = _a_vendre(session, "5", "12")
    hier = aujourd_hui() - timedelta(days=400)
    vendre(session, [ancien], [vendeur], [compte], date_vente=str(hier))
    declarer(session, compte, achat=True, biens=ACHAT["biens"][:1])
    vente = vendre(session, [neuf], [vendeur], [compte])
    assert reste(session, compte)["traitee"] is True
    annuler(session, vente, vendeur)
    session.commit()
    assert reste(session, compte)["traitee"] is False


def test_un_parking_loue_depuis_longtemps_ne_regle_pas_l_arrivee(session):
    compte = compte_de(session, "Durand", LOCATAIRE)
    parking = lot_seul(session, "50", NatureLot.parking)
    _bail(session, compte, parking, date_entree=date(2022, 1, 1))
    declarer(session, compte, emmenage=True, biens=[LOGEMENT])
    bail = _bail(session, compte, lot_seul(session, "12"), date_entree=aujourd_hui())
    assert reste(session, compte)["traitee"] is True
    _supprimer(session, bail)
    assert reste(session, compte)["traitee"] is False


# ── La réponse arrive après le bail ou la vente ───────────────────────────────


@pytest.mark.parametrize("biens", [[], [LOGEMENT], [{**LOGEMENT, "numero": "15"}]])
def test_un_demenagement_dans_la_residence_reste_a_traiter(session, biens):
    """Le bail en cours est celui d'avant : rien ne dit que l'arrivée est faite."""
    compte = compte_de(session, "Durand", LOCATAIRE)
    _bail(session, compte, lot_seul(session, "12"), date_entree=date(2022, 1, 1))
    declarer(session, compte, emmenage=True, biens=biens)
    assert reste(session, compte)["traitee"] is False


@pytest.mark.parametrize("nature", [NatureLot.logement, NatureLot.cave])
def test_un_second_achat_sur_le_meme_lot_reste_a_faire(session, nature):
    compte = compte_de(session, "Nouveau")
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    lot = lot_seul(session, "12", nature)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    vente = vendre(session, [lot], [vendeur], [compte])
    plus_tard = vente.date_vente + timedelta(days=60)
    bien = {"nature": nature.value, "numero": "12"}
    declarer(session, compte, achat=True, date_arrivee=str(plus_tard), biens=[bien])
    assert reste(session, compte)["date"] == plus_tard
    #  À quelques jours près — la remise des clés —, c'est le même.
    remise = str(vente.date_vente + timedelta(days=2))
    declarer(session, compte, achat=True, date_arrivee=remise, biens=[bien])
    assert reste(session, compte)["traitee"] is True


@pytest.mark.parametrize("nom, prenom", [("DURAND", "Zoe"), ("DURAND", None), ("SCI MARTIN", None)])
def test_l_acheteur_ecrit_en_toutes_lettres_perd_aussi_l_ancien_nom(session, nom, prenom):
    """« Effacé dès que la vente est enregistrée » vaut sans compte désigné à la vente."""
    compte = compte_de(session, "Durand", prenom="Zoé", societe="SCI Martin")
    vendeur, (lot,) = _a_vendre(session, "12")
    autre = compte_de(session, "Durand", prenom="Luc")
    for c in (compte, autre):
        declarer(session, c, **ACHAT)
    vendre(session, [lot], [vendeur], [(nom, prenom)])
    assert reste(session, compte)["ancien"] is None
    assert reste(session, compte)["traitee"] is False
    #  Un homonyme au prénom écrit garde le sien.
    assert reste(session, autre)["ancien"] == (
        None if (nom, prenom) == ("DURAND", None) else "Ancien Luc"
    )


@pytest.mark.parametrize(
    "nom, prenom", [("-", None), ("?", "Zoé"), ("山田", None), ("山田", "Zoé")]
)
def test_un_nom_sans_lettre_latine_n_efface_rien(session, nom, prenom):
    """Sa clé est vide, comme celle d'une société absente : tous les comptes y passaient."""
    comptes = [
        compte_de(session, "Durand", prenom="Zoé"),
        compte_de(session, "李", prenom="Zoé", societe=" - "),
    ]
    vendeur, (lot,) = _a_vendre(session, "12")
    for c in comptes:
        declarer(session, c, **ACHAT)
    vendre(session, [lot], [vendeur], [(nom, prenom)])
    assert [reste(session, c)["ancien"] for c in comptes] == ["Ancien Luc"] * 2


def test_un_bien_sans_numero_n_est_pas_un_lot_au_numero_blanc(session):
    compte = compte_de(session, "Durand")
    declarer(session, compte, achat=True, biens=[{"nature": "logement"}])
    (bien,) = arrivee.biens_de(session, arrivee.arrivee_de(session, compte.id))
    assert not arrivee.designe(bien, lot_seul(session, " "))
