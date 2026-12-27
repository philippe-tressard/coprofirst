"""Une ligne d'import de badge ne récrit sur son badge que ce que le geste change.

Le parc fait foi depuis que la ligne est résolue : le badge a pu changer de main. La ligne se lit
donc sur lui, à l'écran comme à la correction.
"""

from __future__ import annotations


import pytest
from sqlmodel import Session, select

from app.models.acces import RemiseAcces
from app.models.bailleur import StatutBail
from app.models.copropriete import Lot
from app.models.core import (
    StatutUtilisateur,
    UserLot,
    Utilisateur,
)
from app.utils.acces_bail import remettre
from app.utils.auto_match_service import _auto_match_acces
from app.utils.rattachement_locataire import (
    lier_locataire,
)
from tests.aides_base import compte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_import_acces import (
    REPRENDRE,
    ROUTES,
    bail_de,
    corriger,
    ligne_a_rattacher,
    lue,
    main_du_badge,
    route_de,
)
from tests.aides_import_acces import cas_fixture, http_fixture  # noqa: F401 — `cas`, `http`
from tests.aides_vente import vente_enregistree


def _remettre_a_nouveau(moteur, cas) -> None:
    with Session(moteur) as s:
        lier_locataire(s, cas["Nouveau"], [s.get(Lot, cas["lot"])])
        s.commit()


def _apres_une_note(http, cas, *, en_cache: bool) -> None:
    """`en_cache` : l'écran d'avant, qui renvoyait toute la ligne avec la note."""
    champs = ("lot_id", "chez_locataire", "user_locataire_id", "refuse_par_locataire")
    vue = lue(http, cas)
    toute = {c: vue[c] for c in champs if c in vue} if en_cache else {}
    corriger(http, cas, **toute, notes_admin="vu")


@pytest.mark.parametrize("en_cache", [False, True])
@pytest.mark.parametrize("refus", [False, True])
def test_changer_la_note_ne_change_pas_le_badge_de_main(moteur, http, cas, en_cache, refus):
    """`refus` : la ligne garde un refus d'avant la remise."""
    if refus and cas["type"].cle == "telecommande":
        corriger(http, cas, refuse_par_locataire=True)
    _apres_une_note(http, cas, en_cache=en_cache)
    assert main_du_badge(moteur, cas) == (None, False)
    _remettre_a_nouveau(moteur, cas)
    for _ in range(2):
        _apres_une_note(http, cas, en_cache=en_cache)
        assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)


def test_la_ligne_dit_ou_est_le_badge(moteur, http, cas):
    assert lue(http, cas)["chez_locataire"] is False
    _remettre_a_nouveau(moteur, cas)
    vue = lue(http, cas)
    assert (vue["chez_locataire"], vue["user_locataire_id"]) == (True, cas["Nouveau"])
    assert vue["locataire"]["nom"] == "Nouveau"


def test_lier_le_proprietaire_ne_rend_pas_le_badge_au_locataire_parti(moteur, http, cas):
    corriger(http, cas, user_proprietaire_id=cas["Durand"])
    assert main_du_badge(moteur, cas) == (cas["Durand"], False)


def test_lier_le_proprietaire_laisse_le_badge_a_qui_l_a_recu_depuis(moteur, http, cas):
    _remettre_a_nouveau(moteur, cas)
    corriger(http, cas, user_proprietaire_id=cas["Durand"])
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)


@pytest.mark.parametrize("qui", ["Nouveau", "Ancien"])
def test_choisir_le_locataire_lui_remet_le_badge(moteur, http, cas, qui):
    """« Ancien », de retour : la ligne d'avant son départ le nommait encore."""
    corriger(http, cas, user_locataire_id=cas[qui], chez_locataire=True)
    assert main_du_badge(moteur, cas) == (cas[qui], True)


@pytest.mark.parametrize(
    "avant, apres",
    [
        pytest.param((None, False), ("Durand", False), id="libre"),
        pytest.param(("Nouveau", True), ("Nouveau", True), id="chez-un-autre-locataire"),
        pytest.param((None, True), (None, True), id="chez-un-locataire-sans-compte"),
        pytest.param(("Ancien", True), ("Durand", False), id="encore-chez-le-parti"),
    ],
)
def test_rattacher_laisse_de_cote_un_locataire_parti_et_le_dit(moteur, http, cas, avant, apres):
    route = ligne_a_rattacher(moteur, cas)
    with Session(moteur) as s:
        badge = s.get(cas["type"].modele, cas["badge"])
        badge.user_id, badge.chez_locataire = cas.get(avant[0]), avant[1]
        s.commit()
    reponse = http.post(route)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["deja_partis"] == ["Paul ANCIEN"]
    assert main_du_badge(moteur, cas) == (cas.get(apres[0]), apres[1])


@pytest.mark.parametrize("deja_remis", [False, True])
def test_revenu_par_un_bail_il_n_est_pas_parti(moteur, http, cas, deja_remis):
    route, t = ligne_a_rattacher(moteur, cas), cas["type"]
    with Session(moteur) as s:
        bail = bail_de(s, cas, "Ancien", "lot")
        if deja_remis:
            remettre(s, t.cle, s.get(t.modele, cas["badge"]), bail, cas["Durand"])
        s.commit()
    assert http.post(route).json()["deja_partis"] == []
    assert main_du_badge(moteur, cas) == (cas["Ancien"], True)


@pytest.mark.parametrize("bail", ["ailleurs", "termine"])
def test_un_bail_d_un_autre_lot_ou_termine_ne_le_rend_pas_present(moteur, http, cas, bail):
    route = ligne_a_rattacher(moteur, cas)
    with Session(moteur) as s:
        lui = bail_de(s, cas, "Ancien", "autre" if bail == "ailleurs" else "lot")
        lui.statut = StatutBail.termine if bail == "termine" else lui.statut
        s.commit()
    assert http.post(route).json()["deja_partis"] == ["Paul ANCIEN"]
    assert main_du_badge(moteur, cas) == (cas["Durand"], False)


def test_parti_d_un_lot_vendu_le_rattacher_au_lot_lui_remet_le_badge(moteur, http, cas):
    """Le geste que l'écran indique, là où le choisir par le crayon ne suffit pas."""
    route = ligne_a_rattacher(moteur, cas)
    with Session(moteur) as s:
        vente_enregistree(s, [s.get(Lot, cas["lot"])], vendeurs=[s.get(Utilisateur, cas["Durand"])])
        assert http.post(route).json()["deja_partis"] == ["Paul ANCIEN"]
        lier_locataire(s, cas["Ancien"], [s.get(Lot, cas["lot"])])
        s.commit()
    assert main_du_badge(moteur, cas) == (cas["Ancien"], True)


@pytest.mark.parametrize("retour", ["Durand", "Ancien"])
@pytest.mark.parametrize("bail", [False, True])
def test_l_activation_d_un_compte_suit_la_meme_regle(moteur, cas, retour, bail):
    """Le propriétaire s'inscrit, ou le locataire que la ligne nomme sans le lier."""
    ligne_a_rattacher(moteur, cas)
    champ = {"Durand": "user_proprietaire_id", "Ancien": "user_locataire_id"}[retour]
    with Session(moteur) as s:
        setattr(s.get(cas["type"].modele_import, cas["ligne"]), champ, None)
        if bail:
            bail_de(s, cas, "Ancien", "lot")
        s.flush()
        assert _auto_match_acces(s.get(Utilisateur, cas[retour]), s, cas["type"]) == 1
        s.commit()
    assert main_du_badge(moteur, cas) == ((cas["Ancien"], True) if bail else (cas["Durand"], False))


def _sans_proprietaire_connu(moteur, cas, chez, lot_du_badge) -> None:
    with Session(moteur) as s:
        s.get(cas["type"].modele_import, cas["ligne"]).user_proprietaire_id = None
        badge = s.get(cas["type"].modele, cas["badge"])
        badge.lot_id = lot_du_badge
        badge.user_id, badge.chez_locataire = cas[chez], True
        s.commit()


def test_encore_chez_le_parti_sans_proprietaire_connu_il_n_est_a_personne(moteur, http, cas):
    route = ligne_a_rattacher(moteur, cas)
    _sans_proprietaire_connu(moteur, cas, "Ancien", cas["lot"])
    assert http.post(route).status_code == 200
    assert main_du_badge(moteur, cas) == (None, False)


@pytest.fixture()
def remis_depuis(moteur, cas) -> None:
    """La ligne dit le badge chez le propriétaire ; Nouveau l'a reçu depuis."""
    with Session(moteur) as s:
        ligne = s.get(cas["type"].modele_import, cas["ligne"])
        ligne.chez_locataire, ligne.user_locataire_id = False, None
        ligne.user_proprietaire_id = cas["Durand"]
        s.commit()
    _remettre_a_nouveau(moteur, cas)


@pytest.mark.parametrize("geste", REPRENDRE)
@pytest.mark.parametrize("ou", ["lot", "autre", None])
def test_reprendre_le_badge_au_locataire(moteur, http, cas, remis_depuis, geste, ou):
    corriger(http, cas, **geste, lot_id=cas.get(ou))
    assert main_du_badge(moteur, cas) == (cas["Durand"], False)


@pytest.mark.parametrize("geste", REPRENDRE)
def test_reprendre_apres_une_vente_ne_le_laisse_pas_au_locataire(
    moteur, http, cas, remis_depuis, geste
):
    """La ligne nomme encore le vendeur : le badge n'est alors en main de personne de connu."""
    with Session(moteur) as s:
        lot = s.get(Lot, cas["lot"])
        s.add(UserLot(user_id=cas["Durand"], lot_id=lot.id, type_lien="bailleur", actif=False))
        vendeur = s.get(Utilisateur, cas["Durand"])
        acheteur = compte(s, nom="Martin", statut=StatutUtilisateur.copropriétaire_résident)
        vente_enregistree(s, [lot], vendeurs=[vendeur], acheteurs=[acheteur])
        s.commit()
    corriger(http, cas, **geste)
    assert main_du_badge(moteur, cas) == (None, False)


@pytest.mark.parametrize("geste", [*REPRENDRE, "autre"])
def test_reprendre_un_badge_remis_par_un_bail_le_rend_au_bail(moteur, http, cas, geste):
    t = cas["type"]
    with Session(moteur) as s:
        remettre(
            s,
            t.cle,
            s.get(t.modele, cas["badge"]),
            bail_de(s, cas, "Nouveau", "lot"),
            cas["Durand"],
        )
        s.commit()
    corriger(http, cas, notes_admin="vu")
    with Session(moteur) as s:
        assert s.get(t.modele, cas["badge"]).bail_id
    corriger(http, cas, **({"lot_id": cas["autre"]} if geste == "autre" else geste))
    with Session(moteur) as s:
        assert s.get(t.modele, cas["badge"]).bail_id is None
        assert "rendu" in [r.geste for r in s.exec(select(RemiseAcces)).all()]


#  Le geste n'existe que pour elle (`test_symetrie_imports_acces`).
@pytest.mark.parametrize("cas", ["telecommande"], indirect=True)
def test_le_geste_refuser_rend_le_badge_meme_deja_refuse(moteur, http, cas, remis_depuis):
    with Session(moteur) as s:
        s.get(cas["type"].modele_import, cas["ligne"]).refuse_par_locataire = True
        s.commit()
    assert http.post(route_de(cas, "/refuser-locataire")).is_success
    assert main_du_badge(moteur, cas) == (cas["Durand"], False)


@pytest.mark.parametrize("ou", ["autre", None])
def test_corriger_le_seul_lot_rend_le_badge_d_un_locataire_etranger_au_lot(
    moteur, http, cas, remis_depuis, ou
):
    corriger(http, cas, lot_id=cas.get(ou))
    assert main_du_badge(moteur, cas) == (cas["Durand"], False)


@pytest.mark.parametrize("par", ["lien", "bail"])
def test_corriger_le_seul_lot_le_laisse_au_locataire_de_ce_lot(
    moteur, http, cas, remis_depuis, par
):
    with Session(moteur) as s:
        if par == "bail":
            bail_de(s, cas, "Nouveau", "autre")
        else:
            lier_locataire(s, cas["Nouveau"], [s.get(Lot, cas["autre"])])
        s.commit()
    corriger(http, cas, lot_id=cas["autre"])
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)


def test_corriger_le_lot_en_choisissant_le_locataire_le_lui_remet(moteur, http, cas, remis_depuis):
    corriger(http, cas, lot_id=cas["autre"], chez_locataire=True, user_locataire_id=cas["Nouveau"])
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)


@pytest.mark.parametrize("lien_du_badge", ["lot", "autre", None])
def test_de_retour_il_se_choisit_par_le_crayon(moteur, http, cas, lien_du_badge):
    """La ligne dit où est le badge : le rendre au locataire revenu est alors un changement."""
    route = ligne_a_rattacher(moteur, cas)
    _sans_proprietaire_connu(moteur, cas, "Nouveau", cas.get(lien_du_badge))
    assert http.post(route).status_code == 200
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)
    corriger(http, cas, user_locataire_id=cas["Ancien"], chez_locataire=True)
    assert main_du_badge(moteur, cas) == (cas["Ancien"], True)


def test_rattacher_en_masse_nomme_le_locataire_laisse_de_cote(moteur, http, cas):
    ligne_a_rattacher(moteur, cas)
    reponse = http.post(f"/acces/admin/{ROUTES[cas['type'].cle]}/rattacher")
    assert reponse.json()["deja_partis"] == ["Paul ANCIEN"]
    assert main_du_badge(moteur, cas) == (cas["Durand"], False)
