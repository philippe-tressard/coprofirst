"""Le propriétaire que seul le fichier des lots nommait s'inscrit (#4404) : dès que son compte est
rattaché au lot, la demande de badge saisie à SON nom devient la sienne.

Le nom décide, prénom compris. Un doute — un autre copropriétaire, une indivision, deux comptes au
même nom — la laisse telle quelle : elle garde son nom, et s'efface un an après.
"""

from __future__ import annotations

import pytest
from sqlmodel import select

from app.models.copropriete import Lot
from app.models.core import LotImport, RoleUtilisateur, StatutUtilisateur, UserLot, Utilisateur
from app.models.validations import CommandeAcces
from app.utils.auto_match_service import auto_match_pour_utilisateur
from tests.aides_badges import _lier
from tests.aides_demandes_acces import scene_fixture  # noqa: F401 — fixture
from tests.aides_http import client_http, moteur_et_batiments_fixture  # noqa: F401 — fixture
from tests.test_demandes_badge_sans_compte import posseder_sans_compte, saisir


@pytest.fixture(name="lot")
def lot_fixture(scene):
    return posseder_sans_compte(scene)


@pytest.fixture(name="demande")
def demande_fixture(scene, lot):
    return saisir(scene, f"fichier-{lot}", lot)["id"]


def _compte(scene, prenom="Paul", nom="Renard"):
    return client_http(
        scene.moteur,
        RoleUtilisateur.propriétaire,
        prenom=prenom,
        nom=nom,
        statut=StatutUtilisateur.copropriétaire_résident,
    )


def _valider(scene, compte: int) -> None:
    """Le rapprochement joué à la validation d'un compte."""
    with scene.session() as s:
        auto_match_pour_utilisateur(s.get(Utilisateur, compte), s)
        s.commit()


def _est_a(scene, demande: int) -> tuple:
    with scene.session() as s:
        c = s.get(CommandeAcces, demande)
        return c.user_id, c.demandeur_nom


def _au_lot(scene, lot: int) -> set[int]:
    with scene.session() as s:
        return set(s.exec(select(UserLot.user_id).where(UserLot.lot_id == lot)).all())


def test_a_la_validation_de_son_compte_il_retrouve_sa_demande(scene, lot, demande):
    paul, compte = _compte(scene)
    _valider(scene, compte)
    assert _au_lot(scene, lot) == {compte}
    assert _est_a(scene, demande) == (compte, None)
    assert [c["id"] for c in paul.get("/acces/mes-commandes").json()] == [demande]


def test_celle_qui_est_finie_le_suit_aussi(scene, lot, demande):
    scene.geste(demande, "refus")
    _, compte = _compte(scene)
    _valider(scene, compte)
    assert _est_a(scene, demande) == (compte, None)


def _ligne(scene, lot) -> int:
    with scene.session() as s:
        return s.exec(select(LotImport.id).where(LotImport.lot_id == lot)).one()


def test_le_conseil_confirme_son_lot_malgre_un_homonyme_et_la_demande_suit(scene, lot, demande):
    """Deux foyers portent son nom : rien ne bouge tant que le conseil n'a pas dit lequel."""
    _, homonyme = _compte(scene)
    _, compte = _compte(scene)
    for qui in (homonyme, compte):
        _valider(scene, qui)
    assert (_au_lot(scene, lot), _est_a(scene, demande)) == (set(), (None, "Paul RENARD"))

    r = scene.conseil.post(
        f"/admin/utilisateurs/{compte}/lots-du-nom/confirmer",
        json={"import_ids": [_ligne(scene, lot)]},
    )
    assert r.status_code == 200, r.text
    assert _est_a(scene, demande) == (compte, None)


def _resoudre(scene, ligne, compte):
    corps = {"utilisateurs": [{"user_id": compte, "type_lien": "propriétaire"}]}
    r = scene.conseil.patch(f"/lots/admin/imports/{ligne}", json=corps)
    assert r.status_code == 200, r.text
    r = scene.conseil.post(f"/lots/admin/imports/{ligne}/resoudre")
    assert r.status_code == 200, r.text


def _corriger(scene, ligne, compte):
    r = scene.conseil.post(f"/lots/admin/imports/{ligne}/resoudre")
    assert r.status_code == 200, r.text
    corps = {"utilisateurs": [{"user_id": compte, "type_lien": "propriétaire"}]}
    r = scene.conseil.patch(f"/lots/admin/imports/{ligne}", json=corps)
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("geste", [_resoudre, _corriger])
def test_rattache_a_la_main_depuis_l_import_il_la_retrouve_aussi(scene, lot, demande, geste):
    _, compte = _compte(scene)
    geste(scene, _ligne(scene, lot), compte)
    assert _au_lot(scene, lot) == {compte}
    assert _est_a(scene, demande) == (compte, None)


def test_l_acheteur_que_le_fichier_nommait_deja_la_retrouve_a_la_vente(scene, lot, demande):
    _, compte = _compte(scene)
    saisie = {
        "lot_ids": [lot],
        "date_vente": "2026-12-01",
        "acheteurs": [{"compte_id": compte}],
    }
    lu = scene.conseil.post("/admin/ventes/apercu", json=saisie).json()
    r = scene.conseil.post("/admin/ventes", json={**saisie, "empreinte": lu["empreinte"]})
    assert r.status_code in (200, 201), r.text
    assert _est_a(scene, demande) == (compte, None)


# ── Le doute la laisse telle quelle ──────────────────────────────────────────


def _nommer(scene, demande, nom):
    with scene.session() as s:
        c = s.get(CommandeAcces, demande)
        c.demandeur_nom = nom
        s.add(c)
        s.commit()


def _rattacher(scene, lot, *comptes):
    with scene.session() as s:
        for compte in comptes:
            _lier(s, s.get(Utilisateur, compte), s.get(Lot, lot))
        s.commit()


@pytest.mark.parametrize(
    ("nom", "inscrits"),
    [
        ("Paul RENARD", [("Anne", "Renard")]),
        ("Paul RENARD ; Anne RENARD", [("Paul", "Renard")]),
        ("M. et Mme RENARD", [("Paul", "Renard")]),
        ("RENARD", [("Paul", "Renard")]),
        ("Paul RENARD", [("Paul", "Renard"), ("Paul", "Renard")]),
    ],
)
def test_un_doute_sur_le_nom_la_laisse_telle_quelle(scene, lot, demande, nom, inscrits):
    _nommer(scene, demande, nom)
    comptes = [_compte(scene, *qui)[1] for qui in inscrits]
    _rattacher(scene, lot, *comptes)
    _valider(scene, comptes[0])
    assert _est_a(scene, demande) == (None, nom)


def test_la_demande_d_un_autre_lot_ou_d_un_locataire_ne_bouge_pas(scene, lot, demande):
    """Elle suit SON lot : un second lot, encore sans compte, garde la sienne. Et celle qu'un bail
    désigne suit ce bail, jamais le propriétaire du même nom."""
    autre = posseder_sans_compte(scene, "113")
    au_second = saisir(scene, f"fichier-{autre}", autre)["id"]
    du_locataire = saisir(scene, f"fichier-{lot}", lot)["id"]
    with scene.session() as s:
        s.get(CommandeAcces, du_locataire).bail_id = 999
        ligne = s.exec(select(LotImport).where(LotImport.lot_id == autre)).one()
        ligne.nom_coproprietaire = "RENARD Anne"
        s.commit()
    _, compte = _compte(scene)
    _valider(scene, compte)
    assert _est_a(scene, demande) == (compte, None)
    assert _est_a(scene, au_second) == _est_a(scene, du_locataire) == (None, "Paul RENARD")
