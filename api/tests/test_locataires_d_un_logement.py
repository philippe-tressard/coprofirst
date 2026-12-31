"""Second locataire d'un logement : le conseil confirme, sauf même nom de famille (#4456).

Trois chemins rattachent un locataire à son logement ; une seule règle (`second_locataire/accord`)
dit quand le conseil répond d'abord.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.core import (
    ConfigSite,
    Notification,
    RoleUtilisateur,
    StatutUtilisateur,
    TypeLien,
    UserLot,
    Utilisateur,
    Vigik,
)
from app.utils import horloge
from app.utils.annonce_compte import annonce_validation
from app.utils.auto_match_service import auto_match_pour_utilisateur
from app.utils.second_locataire.accord import a_confirmer, bail_d_un_autre
from tests.aides_base import compte
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import vigik_du_lot
from tests.aides_second_locataire import (
    ROUTE,
    cs_fixture,  # noqa: F401 — la fixture `cs`
    lire,
    locataire,
    logement,
    refs,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")

#: Qui est là, et si le second doit alors attendre le conseil.
EN_PLACE = [(None, False), ("Durand", True), ("Leroy", False), ("M. et Mme Leroy", False)]


def _bailleur(s, *lots) -> None:
    b = compte(s, nom="Martin", prenom="Paul", statut=StatutUtilisateur.copropriétaire_bailleur)
    for lot in lots:
        s.add(UserLot(user_id=b.id, lot_id=lot.id, type_lien=TypeLien.bailleur, actif=True))
    s.commit()


def _gestionnaire(s) -> int:
    g = compte(s, nom="Site", prenom="Alix", roles_json=RoleUtilisateur.admin.value)
    g.role = RoleUtilisateur.admin
    s.add(g)
    s.add(ConfigSite(cle="site_manager_user_id", valeur=str(g.id)))
    s.commit()
    return g.id


def _second(s, **champs) -> Utilisateur:
    return locataire(s, "Leroy", "Zoé", cree_le=horloge.maintenant(), **champs)


def _lots_de(s, qui: int) -> set[int]:
    return {
        ul.lot_id for ul in s.exec(select(UserLot).where(UserLot.user_id == qui, UserLot.actif))
    }


def _alertes(s) -> list[str]:
    return [
        n.corps
        for n in s.exec(select(Notification)).all()
        if n.titre == "Second locataire à confirmer"
    ]


@pytest.mark.parametrize(("en_place", "attend"), EN_PLACE)
def test_a_la_validation_par_son_bailleur_inscrit(moteur, en_place, attend):
    with Session(moteur) as s:
        lot = logement(s)
        _bailleur(s, lot)
        _gestionnaire(s)
        if en_place:
            locataire(s, en_place, "Luc", lot)
        badge = vigik_du_lot(s, lot, "V2")
        second = _second(s)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        assert (fait["rattache"], fait["lots_d_office"]) == (int(not attend), 0)
        assert _lots_de(s, second.id) == (set() if attend else {lot.id})
        s.refresh(badge)
        assert (badge.user_id == second.id) is not attend
        annonce = annonce_validation(fait, second)
        assert annonce.ton == ("warning" if attend else "success")
        if attend:
            assert "déjà loué à Luc DURAND" in annonce.texte
            (alerte,) = _alertes(s)
            assert "Zoé LEROY" in alerte and "Luc DURAND" in alerte
        else:
            assert _alertes(s) == []


@pytest.mark.parametrize("en_place", [None, "Durand", "Leroy"])
def test_a_la_validation_par_le_fichier_des_lots(moteur, en_place):
    """Inchangé : ce chemin ne donne d'office qu'un logement libre."""
    with Session(moteur) as s:
        lot = logement(s)
        if en_place:
            locataire(s, en_place, "Luc", lot)
        second = _second(s)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        assert fait["lots_d_office"] == int(en_place is None)
        assert _lots_de(s, second.id) == (set() if en_place else {lot.id})
        if en_place:
            assert "déjà loué" in annonce_validation(fait, second).texte


@pytest.mark.parametrize(("en_place", "attend"), EN_PLACE)
def test_a_sa_reponse_dans_mes_lots(moteur, en_place, attend):
    with Session(moteur) as s:
        lot, cave = logement(s), logement(s, "14")
        _gestionnaire(s)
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
            assert _lots_de(s, ident) == set()
            #  Répondu deux fois, dit une fois.
            assert len(_alertes(s)) == 1
        else:
            assert reponses[0].status_code == 200, reponses[0].text
            assert _lots_de(s, ident) == set(ids)


def test_le_conseil_confirme_et_le_second_recoit_le_logement(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        _bailleur(s, lot)
        locataire(s, "Durand", "Luc", lot)
        badge = vigik_du_lot(s, lot, "V2").id
        second = _second(s)
        auto_match_pour_utilisateur(second, s)
        s.commit()
        qui, lot_id = second.id, lot.id
        assert _lots_de(s, qui) == set()
    (cas,) = lire(cs)
    assert (cas["a_decider"], cas["rattache"]) == (True, False)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        assert _lots_de(s, qui) == {lot_id}
        assert s.get(Vigik, badge).user_id == qui


def test_du_foyer_deja_reconnu_le_troisieme_n_attend_pas(moteur):
    """Un seul de ceux qui sont là porte son nom : c'est son foyer."""
    with Session(moteur) as s:
        lot = logement(s)
        _bailleur(s, lot)
        locataire(s, "Durand", "Luc", lot)
        locataire(s, "Leroy", "Anne", lot)
        troisieme = _second(s)
        assert auto_match_pour_utilisateur(troisieme, s)["rattache"] == 1


def test_deux_locataires_deja_rattaches_ne_bougent_pas(moteur):
    with Session(moteur) as s:
        lot = logement(s)
        _bailleur(s, lot)
        _gestionnaire(s)
        locataire(s, "Durand", "Luc", lot)
        second = locataire(s, "Leroy", "Zoé", lot)
        fait = auto_match_pour_utilisateur(second, s)
        s.commit()
        assert fait["rattache"] == 0 and _lots_de(s, second.id) == {lot.id}
        assert _alertes(s) == []
        assert "déjà loué" not in annonce_validation(fait, second).texte


def test_la_dispense_du_meme_nom_tient_a_un_reglage(moteur, monkeypatch):
    """Sans elle, le conseil confirme aussi une même famille — jamais un logement libre."""
    monkeypatch.setattr("app.utils.second_locataire.accord.MEME_NOM_SUFFIT", False)
    with Session(moteur) as s:
        lot = logement(s)
        _bailleur(s, lot)
        premier = locataire(s, "Leroy", "Anne", cree_le=horloge.maintenant())
        assert auto_match_pour_utilisateur(premier, s)["rattache"] == 1
        assert auto_match_pour_utilisateur(_second(s), s)["rattache"] == 0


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
        qui = _second(s, actif=False).id
    assert len(lire(cs)) == int(not le_sien)
    with Session(moteur) as s:
        second = s.get(Utilisateur, qui)
        assert bail_d_un_autre(second, s.exec(select(LocationBail)).one()) is not le_sien
        assert bool(a_confirmer(s, second, [1])) is not le_sien
