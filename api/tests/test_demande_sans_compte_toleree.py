"""Une demande de badge dont personne n'a de compte n'arrête rien ici (#4370).

La version suivante laisse le conseil en saisir. Revenir à celle-ci n'est qu'un changement
d'image, base inchangée (#1757) : une seule de ces lignes mettait toute la liste des apps
publiées en erreur, et la refuser écrivait une notification à personne.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.models.notifications import Notification
from app.models.validations import CommandeAcces, StatutCommande
from tests.aides_demandes_acces import scene_fixture  # noqa: F401 — fixture
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`


@pytest.fixture(name="orpheline")
def orpheline_fixture(scene) -> int:
    """La base d'après, où `user_id` est facultatif, et une demande qui n'en a pas."""
    with scene.session() as s:
        s.execute(text("ALTER TABLE commande_acces ALTER COLUMN user_id DROP NOT NULL"))
        ident = s.execute(
            text(
                "INSERT INTO commande_acces (lot_id, type, quantite, statut, cree_le)"
                " VALUES (:lot, 'vigik', 1, 'en_attente', now()) RETURNING id"
            ).bindparams(lot=scene.logement)
        ).scalar_one()
        s.commit()
    return ident


def test_les_apps_publiees_gardent_leur_liste(scene, orpheline):
    connue = scene.demander()["id"]
    r = scene.conseil.get("/admin/commandes-acces")
    assert r.status_code == 200, r.text
    assert [c["id"] for c in r.json()] == [connue]


def test_le_conseil_la_voit_sur_le_site_et_lit_pourquoi_elle_ne_s_ouvre_pas(scene, orpheline):
    file = scene.conseil.get("/acces/demandes")
    assert file.status_code == 200, file.text
    assert [(d["id"], d["demandeur_nom"]) for d in file.json()] == [(orpheline, "?")]
    r = scene.conseil.get(f"/acces/demandes/{orpheline}")
    assert r.status_code == 409 and "sans compte" in r.json()["detail"], r.text


@pytest.mark.parametrize(
    ("route", "corps"),
    [
        ("/admin/commandes-acces/{}/traiter", {"action": "refuser"}),
        ("/admin/commandes-acces/{}/traiter", {"action": "accepter"}),
        ("/acces/demandes/{}/refus", {"motif": "Doublon"}),
        ("/acces/demandes/{}/codes", {"codes": ["V-1"]}),
    ],
)
def test_aucun_geste_ne_la_touche(scene, orpheline, route, corps):
    r = scene.conseil.post(route.format(orpheline), json=corps)
    assert r.status_code == 409 and "sans compte" in r.json()["detail"], r.text
    with scene.session() as s:
        assert s.get(CommandeAcces, orpheline).statut == StatutCommande.en_attente
        assert s.query(Notification).count() == 0
    assert scene.courriels == []
