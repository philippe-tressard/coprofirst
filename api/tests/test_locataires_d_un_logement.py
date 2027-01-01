"""Second locataire d'un logement : le conseil confirme, sauf même nom de famille (#4456).

Trois chemins rattachent un locataire à son logement ; une seule règle (`second_locataire/accord`)
dit quand le conseil répond d'abord.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.core import RoleUtilisateur, StatutUtilisateur, Utilisateur, Vigik
from app.utils import horloge
from app.utils.annonce_compte import annonce_validation
from app.utils.auto_match_service import auto_match_pour_utilisateur
from app.utils.nom_du_bail import bail_d_un_autre
from app.utils.second_locataire.accord import a_confirmer
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import vigik_du_lot
from tests.aides_second_locataire import (
    ROUTE,
    alertes,
    bailleur,
    cs_fixture,  # noqa: F401 — la fixture `cs`
    gestionnaire,
    lire,
    locataire,
    logement,
    lots_de,
    nouveau,
    refs,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")

#: Qui est là, et si le second doit alors attendre le conseil.
EN_PLACE = [
    (None, False),
    ("Durand", True),
    ("Leroy", False),
    ("M. et Mme Leroy", False),
    ("Le Roy", False),
]


@pytest.mark.parametrize(("en_place", "attend"), EN_PLACE)
def test_a_la_validation_par_son_bailleur_inscrit(moteur, en_place, attend):
    with Session(moteur) as s:
        lot = logement(s)
        bailleur(s, lot)
        gestionnaire(s)
        if en_place:
            locataire(s, en_place, "Luc", lot)
        badge = vigik_du_lot(s, lot, "V2")
        second = nouveau(s)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        assert (fait["rattache"], fait["lots_d_office"]) == (int(not attend), 0)
        assert lots_de(s, second.id) == (set() if attend else {lot.id})
        s.refresh(badge)
        assert (badge.user_id == second.id) is not attend
        annonce = annonce_validation(fait, second)
        assert annonce.ton == ("warning" if attend else "success")
        if attend:
            assert "déjà loué à Luc DURAND" in annonce.texte
            (alerte,) = alertes(s)
            assert "Zoé LEROY" in alerte and "Luc DURAND" in alerte
        else:
            assert alertes(s) == []


@pytest.mark.parametrize("en_place", [None, "Durand", "Leroy"])
def test_a_la_validation_par_le_fichier_des_lots(moteur, en_place):
    """Inchangé : ce chemin ne donne d'office qu'un logement libre."""
    with Session(moteur) as s:
        lot = logement(s)
        if en_place:
            locataire(s, en_place, "Luc", lot)
        second = nouveau(s)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        assert fait["lots_d_office"] == int(en_place is None)
        assert lots_de(s, second.id) == (set() if en_place else {lot.id})
        if en_place:
            assert "déjà loué" in annonce_validation(fait, second).texte


@pytest.mark.parametrize(("en_place", "attend"), EN_PLACE)
def test_a_sa_reponse_dans_mes_lots(moteur, en_place, attend):
    with Session(moteur) as s:
        lot, cave = logement(s), logement(s, "14")
        gestionnaire(s)
        if en_place:
            locataire(s, en_place, "Luc", lot)
        ids = [lot.id, cave.id]
    http, ident = client_http(
        moteur,
        RoleUtilisateur.résident,
        nom="Leroy",
        prenom="Zoé",
        statut=StatutUtilisateur.locataire,
        nom_proprietaire="Martin",
    )
    reponses = [http.post("/lots/ma-location", json={"lot_ids": ids}) for _ in range(2)]
    with Session(moteur) as s:
        if attend:
            assert [r.status_code for r in reponses] == [409, 409]
            assert "Durand" not in reponses[0].text and "DURAND" not in reponses[0].text
            assert lots_de(s, ident) == set()
            #  Répondu deux fois, dit une fois.
            assert len(alertes(s)) == 1
        else:
            assert reponses[0].status_code == 200, reponses[0].text
            assert lots_de(s, ident) == set(ids)


def test_le_conseil_confirme_et_le_second_recoit_le_logement(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        bailleur(s, lot)
        locataire(s, "Durand", "Luc", lot)
        badge = vigik_du_lot(s, lot, "V2").id
        second = nouveau(s)
        auto_match_pour_utilisateur(second, s)
        s.commit()
        qui, lot_id = second.id, lot.id
        assert lots_de(s, qui) == set()
    (cas,) = lire(cs)
    assert (cas["a_decider"], cas["rattache"]) == (True, False)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id}
        assert s.get(Vigik, badge).user_id == qui


def test_du_foyer_deja_reconnu_le_troisieme_n_attend_pas(moteur):
    """Un seul de ceux qui sont là porte son nom : c'est son foyer."""
    with Session(moteur) as s:
        lot = logement(s)
        bailleur(s, lot)
        locataire(s, "Durand", "Luc", lot)
        locataire(s, "Leroy", "Anne", lot)
        troisieme = nouveau(s)
        assert auto_match_pour_utilisateur(troisieme, s)["rattache"] == 1


def test_deux_locataires_deja_rattaches_ne_bougent_pas(moteur):
    with Session(moteur) as s:
        lot = logement(s)
        bailleur(s, lot)
        gestionnaire(s)
        locataire(s, "Durand", "Luc", lot)
        second = locataire(s, "Leroy", "Zoé", lot)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        assert fait["rattache"] == 0 and lots_de(s, second.id) == {lot.id}
        assert alertes(s) == []
        assert "déjà loué" not in annonce_validation(fait, second).texte


def test_la_dispense_du_meme_nom_tient_a_un_reglage(moteur, monkeypatch):
    """Sans elle, le conseil confirme aussi une même famille — jamais un logement libre."""
    monkeypatch.setattr("app.utils.nom_du_bail.MEME_NOM_SUFFIT", False)
    with Session(moteur) as s:
        lot = logement(s)
        bailleur(s, lot)
        premier = locataire(s, "Leroy", "Anne", cree_le=horloge.maintenant())
        assert auto_match_pour_utilisateur(premier, s)["rattache"] == 1
        assert auto_match_pour_utilisateur(nouveau(s), s)["rattache"] == 0


@pytest.mark.parametrize(
    ("prenom", "elle_seule"), [("Zoé", True), ("Zoé Anne", True), ("Zoé-Anne", False)]
)
def test_son_bail_saisi_ne_fait_pas_un_second_locataire(moteur, cs, prenom, elle_seule):
    """Elle a le logement, et le bail saisi à son nom n'est pas encore lié à son compte."""
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Leroy", "Zoé", lot)
        s.add(LocationBail(lot_id=lot.id, locataire_nom="Leroy", locataire_prenom=prenom))
        s.commit()
    assert len(lire(cs)) == int(not elle_seule)


@pytest.mark.parametrize(
    ("nom", "prenom", "le_sien"), [("Leroy", "Zoé", True), ("Durand", "Leroy", False)]
)
def test_un_bail_saisi_avant_l_inscription(moteur, cs, nom, prenom, le_sien):
    """Attendue par le conseil, elle n'est pas son propre second ; le prénom d'un autre n'est pas
    son nom de famille."""
    with Session(moteur) as s:
        lot = logement(s)
        s.add(LocationBail(lot_id=lot.id, locataire_nom=nom, locataire_prenom=prenom))
        s.commit()
        qui = nouveau(s, actif=False).id
    assert len(lire(cs)) == int(not le_sien)
    with Session(moteur) as s:
        second = s.get(Utilisateur, qui)
        assert bail_d_un_autre(second, s.exec(select(LocationBail)).one()) is not le_sien
        assert bool(a_confirmer(s, second, [1])) is not le_sien
