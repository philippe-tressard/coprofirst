"""Une ligne d'import dit ce que savait le fichier : elle ne reprend pas un badge à qui l'a
aujourd'hui, et ne le donne à quelqu'un d'étranger au lot que si le conseil vient de le choisir
(#4176)."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot
from app.models.core import UserLot, Utilisateur
from app.utils.acces_bail import remettre
from app.utils.auto_match_service import _auto_match_acces
from app.utils.rattachement_locataire import lier_locataire
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_import_acces import (
    ROUTES,
    bail_de,
    corriger,
    ligne_a_rattacher,
    main_du_badge,
    seconde_ligne,
)
from tests.aides_import_acces import cas_fixture, http_fixture  # noqa: F401 — `cas`, `http`
from tests.aides_vente import vente_enregistree


def _badge(moteur, cas, *, qui=None, chez=False, lot="lot") -> None:
    with Session(moteur) as s:
        badge = s.get(cas["type"].modele, cas["badge"])
        badge.lot_id, badge.user_id, badge.chez_locataire = cas.get(lot), cas.get(qui), chez
        s.commit()


def _lier(moteur, cas, compte, lot, nature) -> None:
    with Session(moteur) as s:
        s.add(UserLot(user_id=cas[compte], lot_id=cas[lot], type_lien=nature))
        s.commit()


def _bail_du_badge(moteur, cas) -> int | None:
    with Session(moteur) as s:
        return s.get(cas["type"].modele, cas["badge"]).bail_id


def _rattacher(moteur, http, cas, route, par) -> None:
    """Les trois chemins d'un rattachement : le bouton d'une ligne, toutes, une inscription."""
    if par == "inscription":
        with Session(moteur) as s:
            assert _auto_match_acces(s.get(Utilisateur, cas["Durand"]), s, cas["type"]) == 1
            s.commit()
        return
    masse = f"/acces/admin/{ROUTES[cas['type'].cle]}/rattacher"
    assert http.post(masse if par == "masse" else route).status_code == 200


# ── Le locataire en place garde le badge ────────────────────────────────────

LIGNES = {
    "muette": {},
    "un-inconnu-du-lot": {"chez_locataire": True, "user_locataire_id": "Durand"},
}


@pytest.mark.parametrize("ligne", sorted(LIGNES))
@pytest.mark.parametrize("par", ["ligne", "masse"])
@pytest.mark.parametrize("en_place", ["lien", "bail", "bail-sans-compte"])
def test_une_seconde_ligne_laisse_le_badge_au_locataire_en_place(
    moteur, http, cas, en_place, par, ligne
):
    t = cas["type"]
    with Session(moteur) as s:
        if en_place == "lien":
            lier_locataire(s, cas["Nouveau"], [s.get(Lot, cas["lot"])])
        else:
            qui = "Nouveau" if en_place == "bail" else None
            bail = bail_de(s, cas, qui, "lot")
            bail.locataire_nom, bail.locataire_prenom = "Nouveau", "Paul"
            remettre(s, t.cle, s.get(t.modele, cas["badge"]), bail, cas["Durand"])
        s.commit()
    avant, bail_avant = main_du_badge(moteur, cas), _bail_du_badge(moteur, cas)
    assert avant == (None if en_place == "bail-sans-compte" else cas["Nouveau"], True)
    champs = {c: cas.get(v, v) for c, v in LIGNES[ligne].items()}
    route = seconde_ligne(moteur, cas, lot="lot", **champs)
    _rattacher(moteur, http, cas, route, par)
    assert (main_du_badge(moteur, cas), _bail_du_badge(moteur, cas)) == (avant, bail_avant)


def test_une_ligne_nomme_le_locataire_qu_on_ne_connaissait_pas(moteur, http, cas):
    """« Chez le locataire », sans compte ni bail : la ligne apprend qui il est."""
    _badge(moteur, cas, chez=True)
    route = seconde_ligne(
        moteur, cas, lot="lot", chez_locataire=True, user_locataire_id=cas["Nouveau"]
    )
    assert http.post(route).status_code == 200
    assert main_du_badge(moteur, cas) == (cas["Nouveau"], True)


@pytest.mark.parametrize("lot", ["lot", "autre"])
def test_une_ligne_muette_ne_laisse_pas_au_proprietaire_le_badge_d_un_parti(moteur, http, cas, lot):
    """Il ne loue plus : « chez les copropriétaires » ne le nomme pas."""
    _badge(moteur, cas, qui="Ancien", chez=True)
    assert http.post(seconde_ligne(moteur, cas, lot=lot)).status_code == 200
    assert main_du_badge(moteur, cas) == (None, False)


# ── Le propriétaire que le fichier nomme est-il de ce lot ? ─────────────────


@pytest.mark.parametrize("par", ["ligne", "masse", "inscription"])
@pytest.mark.parametrize("du_lot", [False, True])
def test_rattacher_ne_donne_pas_le_badge_a_un_proprietaire_etranger_au_lot(
    moteur, http, cas, par, du_lot
):
    route = ligne_a_rattacher(moteur, cas)
    _lier(moteur, cas, "Nouveau", "lot", "bailleur")
    if du_lot:
        _lier(moteur, cas, "Durand", "lot", "bailleur")
    with Session(moteur) as s:
        ligne = s.get(cas["type"].modele_import, cas["ligne"])
        ligne.chez_locataire, ligne.user_locataire_id = False, None
        if par == "inscription":
            ligne.user_proprietaire_id = None
        s.commit()
    _rattacher(moteur, http, cas, route, par)
    assert main_du_badge(moteur, cas) == (cas["Durand"] if du_lot else None, False)


@pytest.mark.parametrize("du_lot", [False, True])
def test_le_proprietaire_d_avant_ne_suit_pas_le_badge_au_lot_d_un_autre(moteur, http, cas, du_lot):
    """La seconde ligne ne nomme aucun compte, et met le badge à un autre lot."""
    _badge(moteur, cas, qui="Durand")
    _lier(moteur, cas, "Nouveau", "autre", "bailleur")
    if du_lot:
        _lier(moteur, cas, "Durand", "autre", "bailleur")
    assert http.post(seconde_ligne(moteur, cas, lot="autre")).status_code == 200
    assert main_du_badge(moteur, cas) == (cas["Durand"] if du_lot else None, False)


def test_renvoyer_le_proprietaire_deja_ecrit_est_un_choix(moteur, http, cas):
    _lier(moteur, cas, "Nouveau", "lot", "bailleur")
    with Session(moteur) as s:
        s.get(cas["type"].modele_import, cas["ligne"]).user_proprietaire_id = cas["Durand"]
        s.commit()
    _badge(moteur, cas, qui="Nouveau", chez=True)
    corriger(http, cas, user_proprietaire_id=cas["Durand"], chez_locataire=False)
    assert main_du_badge(moteur, cas) == (cas["Durand"], False)


# ── « Remis au locataire » : lequel ? ───────────────────────────────────────


@pytest.mark.parametrize("dit", [{}, {"user_locataire_id": None}], ids=["tait", "sans-compte"])
@pytest.mark.parametrize("resolue", [True, False])
def test_remis_au_locataire_n_est_pas_remis_a_celui_qui_est_parti(moteur, http, cas, resolue, dit):
    """La ligne nomme encore Ancien, parti ; le badge était chez le propriétaire."""
    route = None if resolue else ligne_a_rattacher(moteur, cas)
    _badge(moteur, cas, qui="Durand")
    with Session(moteur) as s:
        s.get(cas["type"].modele_import, cas["ligne"]).chez_locataire = False
        s.commit()
    corriger(http, cas, chez_locataire=True, **dit)
    if route:
        assert http.post(route).status_code == 200
    assert main_du_badge(moteur, cas) == (None, True)


def test_choisir_l_ancien_locataire_d_un_lot_vendu_lui_remet_le_badge(moteur, http, cas):
    with Session(moteur) as s:
        vente_enregistree(s, [s.get(Lot, cas["lot"])], vendeurs=[s.get(Utilisateur, cas["Durand"])])
    corriger(http, cas, chez_locataire=True, user_locataire_id=cas["Ancien"])
    assert main_du_badge(moteur, cas) == (cas["Ancien"], True)


@pytest.mark.parametrize("loue_l_autre", [False, True])
def test_corriger_le_seul_lot_d_un_badge_remis_par_un_bail_sans_compte(
    moteur, http, cas, loue_l_autre
):
    """Le bail dit de quel lot il est locataire : sans bail sur l'autre, le badge n'y est pas
    « chez le locataire »."""
    t = cas["type"]
    with Session(moteur) as s:
        baux = [bail_de(s, cas, None, lot) for lot in ("lot", "autre")[: 1 + loue_l_autre]]
        for bail in baux:
            bail.locataire_nom, bail.locataire_prenom = "Nouveau", "Paul"
        remettre(s, t.cle, s.get(t.modele, cas["badge"]), baux[0], cas["Durand"])
        s.commit()
    corriger(http, cas, lot_id=cas["autre"])
    assert main_du_badge(moteur, cas) == (None, loue_l_autre)
    with Session(moteur) as s:
        bail_id = _bail_du_badge(moteur, cas)
        assert (s.get(LocationBail, bail_id).lot_id if bail_id else None) == (
            cas["autre"] if loue_l_autre else None
        )


def test_corriger_le_seul_lot_d_un_badge_chez_un_locataire_inconnu(moteur, http, cas):
    """Le fichier le disait chez le locataire, sans bail ni compte : le bon lot est le sien."""
    _badge(moteur, cas, chez=True)
    corriger(http, cas, lot_id=cas["autre"])
    assert main_du_badge(moteur, cas) == (None, True)
    corriger(http, cas, lot_id=None)
    assert main_du_badge(moteur, cas) == (None, False)
