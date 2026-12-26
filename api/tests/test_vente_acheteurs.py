"""Le conseil dit quel compte est l'acheteur noté par son nom, et ce qu'on lui remet (#4129)."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.core import ConfigSite, RoleUtilisateur, StatutUtilisateur, TypeLien
from app.models.ventes import VentePartie
from app.utils.textes_legaux.identite import CLE_CONTACT
from app.utils.vente_acheteurs import (
    acheteurs_sans_compte,
    confirmer_l_acheteur,
    rattacher_acheteurs,
)
from app.utils.vente_annulation import annuler, motif_de_refus
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import (
    conseil,
    lot_neuf,
    rattacher_au_lot,
    refus_leve,
)
from tests.aides_vente import (
    BAILLEUR,
    LOCATAIRE,
    compte_de,
    liens_du_lot,
    lot_loue,
    releve_de_la_base,
    vendre,
)

SOCIETE = ("SCI Les Tilleuls", None)


def _confirmer(session, vente, partie, compte, acteur):
    confirmer_l_acheteur(session, vente, partie.id, compte, acteur)
    session.commit()


def _refus(session, vente, partie, compte, acteur) -> tuple[int, str]:
    try:
        return refus_leve(lambda: _confirmer(session, vente, partie, compte, acteur))
    finally:
        session.rollback()


def _vendu_a_une_societe(session):
    """Le lot, qui enregistre, la vente, et l'acheteuse à reconnaître."""
    lot, acteur = lot_neuf(session, "12"), conseil(session)
    vendeur = compte_de(session, "Ancien")
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    vente = vendre(session, [lot], [vendeur], [SOCIETE], acteur=acteur)
    return lot, acteur, vente, acheteurs_sans_compte(session, vente.id)[0]


def test_la_societe_confirmee_recoit_le_lot_et_le_bail_et_son_nom_s_efface(session):
    lot, acteur = lot_neuf(session, "12"), conseil(session)
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    bail = lot_loue(session, lot, vendeur)
    gerant = compte_de(session, "Durand", LOCATAIRE)
    avant = releve_de_la_base(session)
    vente = vendre(
        session, [lot], [vendeur], [SOCIETE, ("Martin", "Alix")], bailleur=0, acteur=acteur
    )
    #  Le site ne la reconnaît jamais seul.
    assert rattacher_acheteurs(session) == 0
    societe, autre = acheteurs_sans_compte(session, vente.id)
    _confirmer(session, vente, societe, gerant, acteur)

    assert (gerant.id, "propriétaire", True) in liens_du_lot(session, lot)
    assert gerant.statut == StatutUtilisateur.copropriétaire_résident
    assert bail.bailleur_id == gerant.id
    session.expire_all()
    assert (societe.compte_id, societe.nom, societe.prenom) == (gerant.id, None, None)
    #  Seul le nom confirmé s'efface.
    assert autre.nom == "Martin" and acheteurs_sans_compte(session, vente.id) == [autre]

    #  Et l'annulation rend tout, profil et rôles compris.
    assert motif_de_refus(session, vente) is None
    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant


def test_un_compte_impossible_est_refuse_et_rien_ne_change(session):
    lot, acteur = lot_neuf(session, "12"), conseil(session)
    vendeur, locataire = compte_de(session, "Ancien", BAILLEUR), compte_de(session, "Lu", LOCATAIRE)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    session.add(
        LocationBail(
            lot_id=lot.id,
            bailleur_id=vendeur.id,
            locataire_id=locataire.id,
            date_entree=vendeur.cree_le.date(),
        )
    )
    session.commit()
    vente = vendre(session, [lot], [vendeur], [SOCIETE], acteur=acteur)
    (partie,) = acheteurs_sans_compte(session, vente.id)
    ferme = compte_de(session, "Martin", BAILLEUR, actif=False)
    syndic = compte_de(session, "Second", StatutUtilisateur.syndic, roles="externe")
    avant = releve_de_la_base(session)
    for refuse, dit in (
        (ferme, "pas ouvert"),
        (syndic, "son profil"),
        (vendeur, "déjà un vendeur"),
        (locataire, "terminez d'abord son bail"),
    ):
        code, motif = _refus(session, vente, partie, refuse, acteur)
        assert code == 409 and dit in motif
    assert releve_de_la_base(session) == avant
    assert acheteurs_sans_compte(session, vente.id)[0].nom == SOCIETE[0]


def test_revendu_depuis_le_nom_s_efface_sans_donner_le_lot(session):
    lot, acteur, premiere, partie = _vendu_a_une_societe(session)
    second, gerant = compte_de(session, "Nouveau"), compte_de(session, "Durand", LOCATAIRE)
    vendre(session, [lot], [], [second], acteur=acteur)
    _confirmer(session, premiere, partie, gerant, acteur)
    assert gerant.id not in {qui for qui, _, _ in liens_du_lot(session, lot)}
    assert gerant.statut == LOCATAIRE and partie.nom is None


def test_reconnu_ou_annule_l_acheteur_ne_se_confirme_plus(session):
    _lot, acteur, vente, partie = _vendu_a_une_societe(session)
    gerant, autre = compte_de(session, "Durand"), compte_de(session, "Martin")
    _confirmer(session, vente, partie, gerant, acteur)
    assert _refus(session, vente, partie, autre, acteur)[0] == 404
    annuler(session, vente, acteur)
    session.commit()
    assert _refus(session, vente, partie, autre, acteur)[0] == 404


# ── La route, et le texte à remettre ─────────────────────────────────────────


@pytest.fixture()
def vendu(moteur) -> dict:
    with Session(moteur) as s:
        lot, _, vente, partie = _vendu_a_une_societe(s)
        gerant = compte_de(s, "Durand")
        return {"lot": lot.id, "vente": vente.id, "partie": partie.id, "gerant": gerant.id}


def test_seul_le_conseil_confirme_un_acheteur(moteur, vendu):
    route = f"/admin/ventes/{vendu['vente']}/acheteurs/{vendu['partie']}"
    corps = {"compte_id": vendu["gerant"]}
    for role, code in (
        (None, 401),
        (RoleUtilisateur.résident, 403),
        (RoleUtilisateur.propriétaire, 403),
        (RoleUtilisateur.conseil_syndical, 204),
        (RoleUtilisateur.conseil_syndical, 404),  # déjà reconnu
    ):
        http, _ = client_http(moteur, role)
        assert http.post(route, json=corps).status_code == code, role
    with Session(moteur) as s:
        partie = s.get(VentePartie, vendu["partie"])
        assert (partie.compte_id, partie.nom) == (vendu["gerant"], None)


def test_le_nom_note_se_corrige_ou_s_efface_a_la_demande(moteur, vendu):
    route = f"/admin/ventes/{vendu['vente']}/acheteurs/{vendu['partie']}"
    resident, _ = client_http(moteur, RoleUtilisateur.résident)
    assert resident.patch(route, json={"nom": "Autre"}).status_code == 403
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert http.patch(route, json={"nom": " Martin ", "prenom": "Alix"}).status_code == 204
    fiche = f"/admin/fiches/lots/{vendu['lot']}"
    (vente,) = http.get(fiche).json()["ventes"]
    assert vente["acheteurs"] == ["Alix MARTIN"]
    #  Effacé : la vente reste, sans personne à attendre ni à informer.
    assert http.patch(route, json={"nom": "", "prenom": "Alix"}).status_code == 204
    (vente,) = http.get(fiche).json()["ventes"]
    assert (vente["acheteurs"], vente["sans_compte"], vente["a_remettre"]) == ([], [], None)
    with Session(moteur) as s:
        partie = s.get(VentePartie, vendu["partie"])
        assert (partie.nom, partie.prenom) == (None, None)
    assert http.patch(route, json={"nom": "Martin"}).status_code == 404


def test_le_texte_a_remettre_informe_ou_ne_se_propose_pas(moteur, vendu):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    route = f"/admin/fiches/lots/{vendu['lot']}"
    (vente,) = http.get(route).json()["ventes"]
    (attendu,) = vente["sans_compte"]
    assert (attendu["id"], attendu["nom"]) == (vendu["partie"], "SCI LES TILLEULS")
    #  Sans adresse où exercer ses droits, il n'informe pas.
    assert vente["a_remettre"] is None
    with Session(moteur) as s:
        ligne = s.exec(select(ConfigSite).where(ConfigSite.cle == CLE_CONTACT)).first()
        ligne = ligne or ConfigSite(cle=CLE_CONTACT, valeur="")
        ligne.valeur = "droits@exemple.test"
        s.add(ligne)
        s.commit()
    (vente,) = http.get(route).json()["ventes"]
    for langue, ans, page in (("fr", "2 ans", "confidentialité"), ("en", "2 years", "privacy")):
        texte = vente["a_remettre"][langue]
        assert "droits@exemple.test" in texte and ans in texte and page in texte
        assert "/politique-de-confidentialite" in texte and "CNIL" in texte
        assert "TILLEULS" not in texte.upper()
    #  Reconnu, il n'y a plus rien à remettre.
    corps = {"compte_id": vendu["gerant"]}
    http.post(f"/admin/ventes/{vendu['vente']}/acheteurs/{vendu['partie']}", json=corps)
    (vente,) = http.get(route).json()["ventes"]
    assert (vente["sans_compte"], vente["a_remettre"]) == ([], None)
