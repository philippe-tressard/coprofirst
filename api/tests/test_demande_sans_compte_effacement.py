"""Une personne sans compte demande l'effacement de ses données (#4404) : sa demande de badge
s'efface avant l'échéance d'un an, par l'administrateur, et le geste se journalise.

Rien ne garde son nom : ni la demande, ni ses étapes, ni les notifications qui le citaient. Le badge
posé reste au lot. Celle d'un compte part avec lui ; celle dont le badge est posé se termine d'abord.
"""

from __future__ import annotations

import logging
from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot
from app.models.notifications import Notification
from app.models.validations import CommandeAcces
from app.utils import horloge
from app.utils.demandes_acces.conservation import effacer, purger
from app.utils.demandes_acces.etapes import verrouiller
from app.utils.types_acces import VIGIK
from tests.aides_demandes_acces import regler, scene_fixture  # noqa: F401 — fixture
from tests.aides_demandes_sans_compte import (
    LOCATAIRE,
    louer_sans_compte,
    posseder_sans_compte,
    saisir,
)
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — fixture


def _supprimer(scene, demande, attendu=204, qui=None):
    r = (qui or scene.admin).delete(f"/acces/demandes/{demande}")
    assert r.status_code == attendu, r.text
    return r


def _baux(scene) -> list[int]:
    with scene.session() as s:
        return list(s.exec(select(LocationBail.id)).all())


def _qui_la_nomment(scene) -> list[str]:
    with scene.session() as s:
        return [n.corps for n in s.exec(select(Notification)).all() if LOCATAIRE in n.corps]


@pytest.fixture(name="demande")
def demande_fixture(scene):
    regler(scene)
    return saisir(scene, f"bail-{louer_sans_compte(scene)}", scene.logement)["id"]


def test_la_demande_part_en_entier_avec_les_notifications_qui_nomment_la_personne(
    scene, demande, caplog
):
    d_un_compte = scene.demander()["id"]
    assert len(_qui_la_nomment(scene)) >= 2  # le bailleur, et le reste du conseil
    assert scene.lire(demande)["peut_effacer"] is True
    with caplog.at_level(logging.INFO):
        _supprimer(scene, demande)
    [ligne] = [r.getMessage() for r in caplog.records if "demande_badge_effacee" in r.getMessage()]
    assert f"demande {demande}" in ligne and "MOREL" not in ligne

    assert _qui_la_nomment(scene) == []
    assert scene.conseil.get(f"/acces/demandes/{demande}").status_code == 404
    with scene.session() as s:
        assert [c.id for c in s.exec(select(CommandeAcces)).all()] == [d_un_compte]
        assert s.exec(select(Notification)).all()  # celles des autres demandes restent


def test_close_elle_s_efface_et_le_badge_pose_reste_au_lot(scene, demande):
    scene.badge(code="V-1", batiment=scene.batiment)
    scene.geste(demande, "codes", codes=["V-1"])
    scene.geste(demande, "affectation")
    #  Il reste à remettre le badge et à le facturer : on termine d'abord.
    assert scene.lire(demande)["peut_effacer"] is False
    assert "terminez-la" in _supprimer(scene, demande, attendu=409).json()["detail"]
    scene.geste(demande, "site")
    corps = {"remis_par_id": scene.conseil_id, "le": "2026-12-30", "lieu": "bal_demandeur"}
    scene.geste(demande, "remise", **corps)
    assert scene.geste(demande, "facturation", montant_centimes=1200)["peut_effacer"] is True

    _supprimer(scene, demande)
    with scene.session() as s:
        badge = s.exec(select(VIGIK.modele).where(VIGIK.modele.code == "V-1")).one()
        assert badge.lot_id == scene.logement


def test_celle_d_un_compte_part_avec_lui(scene):
    demande = scene.demander()["id"]
    assert scene.lire(demande)["peut_effacer"] is False
    assert "avec son compte" in _supprimer(scene, demande, attendu=409).json()["detail"]


def test_seul_l_administrateur_efface(scene, demande):
    for qui in (scene.conseil, scene.proprio):
        _supprimer(scene, demande, attendu=403, qui=qui)
    assert scene.lire(demande)["demandeur_nom"] == LOCATAIRE


def test_un_an_apres_les_notifications_qui_la_nomment_partent_aussi(scene, demande):
    with scene.session() as s:
        purger(s, horloge.maintenant() + timedelta(days=366))
        s.commit()
        assert s.get(CommandeAcces, demande) is None
    assert _qui_la_nomment(scene) == []


def test_une_autre_demande_de_la_meme_personne_garde_ses_notifications(scene, demande):
    """La première s'efface un an après sa fin ; la seconde attend encore, et personne ne l'a lue."""
    [bail] = _baux(scene)
    seconde = saisir(scene, f"bail-{bail}", scene.logement, type="telecommande")["id"]
    avant = _qui_la_nomment(scene)
    _supprimer(scene, demande)
    assert len(_qui_la_nomment(scene)) == len(avant) // 2
    with scene.session() as s:
        restent = {(n.titre, n.lien) for n in s.exec(select(Notification)).all()}
    assert ("Votre locataire demande un badge : Télécommande", "/mon-lot") in restent
    assert not any(titre.endswith(": Vigik") for titre, _ in restent)
    _supprimer(scene, seconde)
    assert _qui_la_nomment(scene) == []


def test_le_nom_du_lot_a_change_la_notification_du_bailleur_part_quand_meme(scene, demande):
    with scene.session() as s:
        s.get(Lot, scene.logement).nom_courant = "Loge"
        s.commit()
    _supprimer(scene, demande)
    assert _qui_la_nomment(scene) == []


def test_effacee_pendant_qu_un_autre_la_traite_elle_est_introuvable(scene, demande):
    with scene.session() as s:
        ouverte = s.get(CommandeAcces, demande)
        _supprimer(scene, demande)
        for geste in (verrouiller, effacer):
            with pytest.raises(HTTPException) as refus:
                geste(s, ouverte)
            assert refus.value.status_code == 404


def test_le_meme_nom_sur_un_autre_lot_garde_ses_notifications(scene, demande):
    lot = posseder_sans_compte(scene)
    autre = saisir(scene, f"fichier-{lot}", lot)["id"]
    with scene.session() as s:
        s.get(CommandeAcces, autre).demandeur_nom = LOCATAIRE
        s.commit()
    avant = len(_qui_la_nomment(scene))
    _supprimer(scene, autre)
    assert len(_qui_la_nomment(scene)) == avant
