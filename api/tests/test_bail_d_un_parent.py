"""Deux personnes du même nom se suivent sur un lot : à chacune son bail (#4482).

- celui qui part rejoint SON bail, et rend le lot et ses badges le jour dit ;
- celle dont le bail commence ensuite vit déjà là avec lui : elle a son lot sans attendre ce jour ;
- deux qui succèdent ENSEMBLE à un autre foyer ont chacun leur bail, et entrent le même jour ;
- déjà logée par le conseil, seuls les baux à son nom la rejoignent : celui d'un parent reste à lui.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.core import Utilisateur, Vigik
from app.utils import horloge
from app.utils.auto_match_service import auto_match_pour_utilisateur
from app.utils.porteurs_acces import porteurs
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import vigik_du_lot
from tests.aides_lots_demandes import (
    bail_qui_attend,
    demander,
    inscrite,
    le_jour_du_depart_passe,
    proposes,
    un_logement_et_une_cave,
)
from tests.aides_second_locataire import (
    ROUTE,
    bailleur,
    cs_fixture,  # noqa: F401 — la fixture `cs`
    locataire,
    logement,
    lots_de,
    refs,
    siens,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")

PORTES = ["bailleur", "fichier", "mes lots"]
ZOE = {"locataire_nom": "Leroy", "locataire_prenom": "Zoé"}


def _deux_de_suite(s, lot, suivante: str, porte: str, partant=("Leroy", "Marc")) -> list[int]:
    """Ce Leroy part dans dix jours, et cette Leroy lui succède ; rend leurs deux baux."""
    chez = bailleur(s, lot) if porte == "bailleur" else None
    second = bail_qui_attend(s, lot, "Leroy", suivante, chez, partant=partant)
    premier = s.exec(select(LocationBail).where(LocationBail.id != second.id)).one()
    return [premier.id, second.id]


def _entrer(moteur, http, qui: int, porte: str, lots: set[int]) -> None:
    """Par son bailleur ou le fichier des lots, à la validation ; ou par sa réponse."""
    if porte == "mes lots":
        assert demander(http, lots).status_code == 200
        return
    with Session(moteur) as s:
        auto_match_pour_utilisateur(s.get(Utilisateur, qui), s)
        s.commit()


def _baux_de(s, qui: int) -> set[int]:
    return set(s.exec(select(LocationBail.id).where(LocationBail.locataire_id == qui)).all())


def _tient(s, qui: int, badge_id: int) -> tuple[set[int], bool]:
    return lots_de(s, qui), s.get(Vigik, badge_id).user_id == qui


@pytest.mark.parametrize("porte", PORTES)
@pytest.mark.parametrize("suivante", ["Zoé", "Lise"])
@pytest.mark.parametrize("prenom", ["Marc", "Marc Luc"])
def test_celui_qui_part_a_son_bail_jusqu_a_son_depart(moteur, monkeypatch, porte, suivante, prenom):
    with Session(moteur) as s:
        lot = logement(s)
        badge_id, lot_id = vigik_du_lot(s, lot, "V12").id, lot.id
        sien, suivant = _deux_de_suite(s, lot, suivante, porte)
    http, marc = inscrite(moteur, prenom=prenom)
    _entrer(moteur, http, marc, porte, {lot_id})
    with Session(moteur) as s:
        assert _tient(s, marc, badge_id) == ({lot_id}, True)
        assert _baux_de(s, marc) == {sien}

    le_jour_du_depart_passe(moteur, monkeypatch)
    with Session(moteur) as s:
        assert _tient(s, marc, badge_id) == (set(), False)
        assert s.get(LocationBail, sien).statut == StatutBail.termine
        assert s.get(LocationBail, suivant).statut == StatutBail.actif


@pytest.mark.parametrize("avec_cave", [False, True], ids=["un logement", "et une cave"])
@pytest.mark.parametrize("inscrit", ["avant ce jour", "apres ce jour"])
@pytest.mark.parametrize("porte", ["fichier", "mes lots"])
def test_sans_prenom_au_bail_le_suivant_entre_a_son_depart(
    moteur, monkeypatch, porte, inscrit, avec_cave
):
    """« Leroy » part, Luc Durand est attendu. Zoé n'a rien d'office ; elle a le logement si elle
    répond qu'elle le loue. Ce jour-là, tout est à Luc : son bail, les lots, et le badge — sauf déjà
    inscrit, celui que personne n'avait en main, qui reste à remettre."""
    repond = porte == "mes lots"
    with Session(moteur) as s:
        lots = un_logement_et_une_cave(s) if avec_cave else [logement(s)]
        badge_id, lot_id, ids = vigik_du_lot(s, lots[0], "V12").id, lots[0].id, {x.id for x in lots}
        de_luc = bail_qui_attend(s, lots[0], "Durand", "Luc", partant=("Leroy", None)).id
    http, zoe = inscrite(moteur)
    _entrer(moteur, http, zoe, porte, {lot_id})
    if inscrit == "avant ce jour":
        http, luc = inscrite(moteur, "Durand", "Luc")
        _entrer(moteur, http, luc, "fichier", ids)
        with Session(moteur) as s:
            assert _tient(s, luc, badge_id) == (ids - {lot_id}, False)
    with Session(moteur) as s:
        assert _tient(s, zoe, badge_id) == ({lot_id} if repond else set(), repond)

    le_jour_du_depart_passe(moteur, monkeypatch)
    with Session(moteur) as s:
        assert _tient(s, zoe, badge_id) == (set(), False)
    if inscrit == "apres ce jour":
        http, luc = inscrite(moteur, "Durand", "Luc")
        _entrer(moteur, http, luc, "fichier", ids)
    with Session(moteur) as s:
        a_le_badge = repond or inscrit == "apres ce jour"
        assert (_tient(s, luc, badge_id), _baux_de(s, luc)) == ((ids, a_le_badge), {de_luc})


#: Qui vit déjà là : le nom saisi sur le bail qui finit — ou rien, on n'en sait rien —, ou un
#: compte lié au lot.
@pytest.mark.parametrize("partant", ["Marc", None, "sans nom", "compte"])
@pytest.mark.parametrize("porte", PORTES)
def test_elle_vit_deja_la_et_a_son_lot_tout_de_suite(moteur, porte, partant):
    """La validation ne lui donne pas son bail seul : il fermerait la question qui lui donne le lot."""
    with Session(moteur) as s:
        lot = logement(s)
        badge_id, lot_id = vigik_du_lot(s, lot, "V12").id, lot.id
        if partant == "compte":
            locataire(s, "Leroy", "Lise", lot)
            _deux_de_suite(s, lot, "Zoé", porte, ("Perrin", "Marc"))
            s.add(LocationBail(lot_id=lot_id, locataire_nom="Leroy", locataire_prenom="Marc"))
            s.commit()
        elif partant == "sans nom":
            _, suivant = _deux_de_suite(s, lot, "Zoé", porte, (None, None))
            encore = s.get(LocationBail, suivant)
            entree = encore.date_entree + timedelta(days=4)
            zoe = {"locataire_nom": "Leroy", "locataire_prenom": "Zoé", "date_entree": entree}
            s.add(LocationBail(lot_id=lot_id, bailleur_id=encore.bailleur_id, **zoe))
            s.commit()
        else:
            _deux_de_suite(s, lot, "Zoé", porte, ("Leroy", partant))
    http, zoe = inscrite(moteur)
    if porte != "mes lots":
        _entrer(moteur, http, zoe, porte, {lot_id})
        with Session(moteur) as s:
            assert (_baux_de(s, zoe), lots_de(s, zoe)) == (set(), set())
        assert proposes(http) == {lot_id}
    _entrer(moteur, http, zoe, "mes lots", {lot_id})
    with Session(moteur) as s:
        #  Lise, elle, a déjà le badge en main, et le garde.
        assert _tient(s, zoe, badge_id) == ({lot_id}, partant != "compte")


@pytest.mark.parametrize("porte", PORTES)
def test_deux_baux_d_une_parente_ne_le_logent_pas_avant_le_jour(moteur, porte):
    """Zoé finit un bail et en a un second à la suite : Marc, du même nom, n'a pas le lot pour autant."""
    with Session(moteur) as s:
        lot = logement(s)
        badge_id, lot_id = vigik_du_lot(s, lot, "V12").id, lot.id
        _deux_de_suite(s, lot, "Zoé", porte, ("Leroy", "Zoé"))
    http, marc = inscrite(moteur, prenom="Marc")
    for par in dict.fromkeys([porte, "mes lots"]):
        _entrer(moteur, http, marc, par, {lot_id})
        with Session(moteur) as s:
            assert _tient(s, marc, badge_id) == (set(), False)


def test_la_cave_a_son_nom_la_rejoint_et_le_logement_du_couple_est_a_elle(moteur):
    """Chaque lot se juge sur qui y vit : personne n'est dans la cave."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        du_couple = _deux_de_suite(s, lot, "Zoé", "mes lots")
        bail = LocationBail(lot_id=cave.id, locataire_nom="Leroy", locataire_prenom="Zoé")
        s.add(bail)
        s.commit()
        ids, sien = {lot.id, cave.id}, bail.id
    http, zoe = inscrite(moteur)
    _entrer(moteur, http, zoe, "mes lots", ids)
    with Session(moteur) as s:
        assert (lots_de(s, zoe), _baux_de(s, zoe)) == (ids, {sien})
        assert {s.get(LocationBail, i).locataire_id for i in du_couple} == {None}


@pytest.mark.parametrize("porte", PORTES)
@pytest.mark.parametrize("partant_inscrit", [False, True], ids=["sans compte", "avec compte"])
@pytest.mark.parametrize("ordre", [("Marc", "Zoé"), ("Zoé", "Marc")], ids=" puis ".join)
def test_deux_qui_succedent_a_un_autre_foyer_entrent_le_meme_jour(
    moteur, monkeypatch, ordre, partant_inscrit, porte
):
    """Ni l'un ni l'autre n'habite là : chacun a son bail, et attend le départ de Perrin."""
    with Session(moteur) as s:
        lot = logement(s)
        badge_id, lot_id = vigik_du_lot(s, lot, "V12").id, lot.id
        de_perrin, de_zoe = _deux_de_suite(s, lot, "Zoé", porte, ("Perrin", "Luc"))
        attendu = s.get(LocationBail, de_zoe)
        jour = attendu.date_entree
        marc = {"locataire_nom": "Leroy", "locataire_prenom": "Marc", "date_entree": jour}
        de_marc = LocationBail(lot_id=lot_id, bailleur_id=attendu.bailleur_id, **marc)
        s.add(de_marc)
        #  Perrin a le badge en main : c'est de lui qu'il leur vient.
        bail, badge = s.get(LocationBail, de_perrin), s.get(Vigik, badge_id)
        badge.chez_locataire, badge.bail_id = True, de_perrin
        if partant_inscrit:
            bail.locataire_id = badge.user_id = locataire(s, "Perrin", "Luc", lot).id
        s.add_all([bail, badge])
        s.commit()
        siens = {"Zoé": de_zoe, "Marc": de_marc.id}
    eux = {}
    for prenom in ordre:
        http, eux[prenom] = inscrite(moteur, prenom=prenom)
        _entrer(moteur, http, eux[prenom], porte, {lot_id})
    with Session(moteur) as s:
        for prenom, qui in eux.items():
            assert (_baux_de(s, qui), lots_de(s, qui)) == ({siens[prenom]}, set())
        assert not porteurs(s, s.get(Vigik, badge_id)) & set(eux.values())

    le_jour_du_depart_passe(moteur, monkeypatch)
    assert horloge.aujourd_hui() == jour
    with Session(moteur) as s:
        assert s.get(LocationBail, de_perrin).statut == StatutBail.termine
        for prenom, qui in eux.items():
            assert (_baux_de(s, qui), lots_de(s, qui)) == ({siens[prenom]}, {lot_id})
        assert set(eux.values()) <= porteurs(s, s.get(Vigik, badge_id))


@pytest.mark.parametrize("occupe", [True, False], ids=["Durand y loue", "personne n'y loue"])
@pytest.mark.parametrize("quel", ["logement", "cave"])
def test_son_bail_sur_un_lot_ne_repond_pas_pour_l_autre(moteur, quel, occupe):
    """Un lot a un bail à son nom ; l'autre attend Marc, du même nom. Si Luc Durand y loue, le
    conseil confirme — et si c'est le logement, pour toute la réponse."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        autre, sien = (lot, cave) if quel == "logement" else (cave, lot)
        bail = LocationBail(lot_id=sien.id, locataire_nom="Leroy", locataire_prenom="Zoé")
        s.add(bail)
        de_marc = bail_qui_attend(s, autre, "Leroy", "Marc").id
        if occupe:
            locataire(s, "Durand", "Luc", autre)
        ids, sien_id, bail_id = {lot.id, cave.id}, sien.id, bail.id
    http, zoe = inscrite(moteur)
    reponse = demander(http, ids)
    tout_attend = occupe and quel == "logement"
    assert reponse.status_code == (409 if tout_attend else 200), reponse.text
    with Session(moteur) as s:
        donnes = set() if tout_attend else {sien_id} if occupe else ids
        assert (lots_de(s, zoe), _baux_de(s, zoe)) == (donnes, set() if tout_attend else {bail_id})
        assert s.get(LocationBail, de_marc).locataire_prenom == "Marc"


def _logee_par_le_conseil(moteur, cs):
    """Anne Morel loue le logement ; le conseil répond que Zoé vit avec elle."""
    http, zoe = inscrite(moteur)
    (cas,) = [c for c in siens(cs, zoe) if c["ancien"]["nom_affiche"] == "Anne MOREL"]
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    return http, zoe


@pytest.mark.parametrize("au_logement", ["Zoé", "Marc", None])
def test_deja_logee_la_cave_est_a_elle_et_son_parent_garde_son_bail(moteur, cs, au_logement):
    """Le bail du logement est au nom de Zoé, et la rejoint ; à celui de Marc, ou absent, non."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        locataire(s, "Morel", "Anne", lot)
        marc = {"locataire_nom": "Leroy", "locataire_email": "marc.leroy@example.org"}
        de_marc = LocationBail(lot_id=cave.id, locataire_prenom="Marc", **marc)
        du_logement = LocationBail(
            lot_id=lot.id, locataire_nom="Leroy", locataire_prenom=au_logement
        )
        s.add_all([de_marc, du_logement] if au_logement else [de_marc])
        s.commit()
        badge = vigik_du_lot(s, cave, "V14")
        badge.chez_locataire, badge.bail_id = True, de_marc.id
        s.add(badge)
        s.commit()
        ids, bail_id, badge_id = {lot.id, cave.id}, de_marc.id, badge.id
        sien = {du_logement.id} if au_logement == "Zoé" else set()
        cave_id = cave.id
    http, zoe = _logee_par_le_conseil(moteur, cs)
    with Session(moteur) as s:
        assert _baux_de(s, zoe) == sien
    assert demander(http, {cave_id}).status_code == 200
    with Session(moteur) as s:
        assert (lots_de(s, zoe), _baux_de(s, zoe)) == (ids, sien)
        bail, badge = s.get(LocationBail, bail_id), s.get(Vigik, badge_id)
        assert (bail.locataire_id, bail.locataire_prenom) == (None, "Marc")
        assert bail.locataire_email == "marc.leroy@example.org"
        assert (badge.bail_id, badge.user_id) == (bail_id, None)


def test_deja_logee_la_cave_d_un_autre_attend_meme_si_son_parent_y_est_attendu(moteur, cs):
    """Luc Durand loue la cave et y reste : le bail de Marc ne la donne pas à Zoé."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        locataire(s, "Morel", "Anne", lot)
        locataire(s, "Durand", "Luc", cave)
        bail_id = bail_qui_attend(s, cave, "Leroy", "Marc").id
        lot_id, cave_id = lot.id, cave.id
    http, zoe = _logee_par_le_conseil(moteur, cs)
    assert demander(http, {cave_id}).status_code == 409
    with Session(moteur) as s:
        assert (lots_de(s, zoe), _baux_de(s, zoe)) == ({lot_id}, set())
        assert s.get(LocationBail, bail_id).locataire_prenom == "Marc"


def test_meme_foyer_cherche_ses_baux_sur_tous_les_lots(moteur, cs):
    """Son bail est à la cave : « Leroy », au logement que le conseil lui donne, est donc un autre."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        locataire(s, "Morel", "Anne", lot)
        de_leroy = LocationBail(lot_id=lot.id, locataire_nom="Leroy")
        s.add_all([de_leroy, LocationBail(lot_id=cave.id, **ZOE)])
        s.commit()
        lot_id, bail_id = lot.id, de_leroy.id
    _, zoe = _logee_par_le_conseil(moteur, cs)
    with Session(moteur) as s:
        assert (lots_de(s, zoe), _baux_de(s, zoe)) == ({lot_id}, set())
        assert s.get(LocationBail, bail_id).locataire_nom == "Leroy"
