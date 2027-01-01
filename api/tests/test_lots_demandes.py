"""Les lots demandés, et la réponse du conseil (#4456).

- dans chaque situation de `DEMANDES`, sans bail à son nom, le geste du conseil donne les lots
  demandés ou les laisse à demander ;
- un bail saisi à ses nom et prénom la rejoint, même s'il attend encore son jour d'entrée ;
- une alerte nomme un geste qui ajoute quelqu'un au logement, jamais un geste qui en retire.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.bailleur import GesteBail, LocationBail, NatureGeste, StatutBail
from app.models.core import RoleUtilisateur, StatutUtilisateur, TypeLot, Utilisateur, Vigik
from app.utils import horloge
from app.utils.auto_match_service import auto_match_pour_utilisateur
from app.utils.second_locataire.accord import a_confirmer
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import vigik_du_lot
from tests.aides_second_locataire import (
    DEMANDES,
    ROUTE,
    ajouter_au_fichier,
    alertes,
    bailleur,
    cs_fixture,  # noqa: F401 — la fixture `cs`
    gestionnaire,
    locataire,
    logement,
    lots_de,
    nouveau,
    refs,
    siens,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")

AU_FICHIER = "Admin › Imports"


def _zoe(moteur, nom="Leroy", prenom="Zoé"):
    """Zoé Leroy, ou un autre, inscrite : son client et son numéro."""
    return client_http(
        moteur,
        RoleUtilisateur.résident,
        nom=nom,
        prenom=prenom,
        statut=StatutUtilisateur.locataire,
        nom_proprietaire="Martin",
    )


def _demander(http, lots):
    return http.post("/lots/ma-location", json={"lot_ids": sorted(lots)})


def _proposes(http) -> set[int]:
    servis = http.get("/lots/ma-location/propositions").json()
    return {lot["id"] for n in ("appartement", "cave", "parking") for lot in servis[n]}


@pytest.mark.parametrize("geste", ["meme-foyer", "depart"])
@pytest.mark.parametrize(
    ("quoi", "rang"), [(quoi, r) for quoi, d in DEMANDES.items() for r in range(d.montres)]
)
def test_aucun_lot_demande_ne_se_perd(moteur, cs, quoi, rang, geste):
    with Session(moteur) as s:
        gestionnaire(s)
        demandes = set(DEMANDES[quoi].poser(s))
    zoe, qui = _zoe(moteur)
    assert _demander(zoe, demandes).status_code == 409
    corps = refs(siens(cs, qui)[rang])
    if geste == "depart":
        corps["parti"] = corps["ancien"]
    assert cs.post(f"{ROUTE}/{geste}", json=corps).status_code == 200

    with Session(moteur) as s:
        restent = demandes - lots_de(s, qui)
    assert restent < demandes, "le geste n'a rien donné"
    assert restent <= _proposes(zoe), "un lot demandé ne peut plus s'obtenir"
    if restent and _demander(zoe, restent).status_code == 409:
        with Session(moteur) as s:
            assert AU_FICHIER in alertes(s)[-1]
        ajouter_au_fichier(moteur, qui, restent)
    with Session(moteur) as s:
        assert lots_de(s, qui) == demandes
    assert _proposes(zoe) == set(), "elle a tout : plus rien à demander"


@pytest.mark.parametrize("geste", ["meme-foyer", "depart"])
def test_le_lot_donne_n_est_pas_un_lot_rendu(moteur, cs, geste):
    """L'historique des lots sans bail montre les retours et les retraits, rien d'autre."""
    with Session(moteur) as s:
        DEMANDES["un seul logement"].poser(s)
    zoe, qui = _zoe(moteur)
    corps = refs(siens(cs, qui)[0])
    if geste == "depart":
        corps["parti"] = corps["ancien"]
    assert cs.post(f"{ROUTE}/{geste}", json=corps).status_code == 200
    assert zoe.get("/bailleur/mes-lots-rendus").json() == []
    assert cs.get("/bailleur/lots-rendus-du-conseil").json() == []


def _un_logement_et_une_cave(s):
    return logement(s), logement(s, "14", TypeLot.cave)


def test_une_reponse_ferme_les_questions(moteur, cs):
    """Comme pour tout locataire : elle a répondu, on ne redemande pas."""
    with Session(moteur) as s:
        lot, cave = _un_logement_et_une_cave(s)
        place = logement(s, "15", TypeLot.parking)
        voisin = logement(s, "16", TypeLot.cave)
        locataire(s, "Durand", "Luc", lot)
        cave_id, autres = cave.id, {place.id, voisin.id}
    zoe, qui = _zoe(moteur)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(siens(cs, qui)[0])).status_code == 200
    assert _proposes(zoe) == {cave_id, *autres}
    assert _demander(zoe, {cave_id}).status_code == 200
    assert _proposes(zoe) == set()
    assert _demander(zoe, autres).status_code == 403


def test_les_questions_restantes_ne_donnent_rien_d_office(moteur, cs):
    """Le reste se demande : relancer l'appariement ne le donne pas, et l'autre logement du
    propriétaire ne se propose plus à qui en a un."""
    with Session(moteur) as s:
        lot, cave = _un_logement_et_une_cave(s)
        locataire(s, "Durand", "Luc", lot)
        lot_id, cave_id = lot.id, cave.id
    zoe, qui = _zoe(moteur)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(siens(cs, qui)[0])).status_code == 200
    with Session(moteur) as s:
        logement(s, "13")
        auto_match_pour_utilisateur(s.get(Utilisateur, qui), s)
        s.commit()
        assert lots_de(s, qui) == {lot_id}
    assert _proposes(zoe) == {cave_id}


def test_un_locataire_rattache_autrement_n_a_pas_de_questions(moteur):
    with Session(moteur) as s:
        lot, _ = _un_logement_et_une_cave(s)
        lot_id = lot.id
    zoe, _ = _zoe(moteur)
    assert _demander(zoe, {lot_id}).status_code == 200
    assert _proposes(zoe) == set()


def _bail_qui_finit(s, lot, nom="Perrin", prenom="Marc", bailleur_id=None) -> LocationBail:
    """Un bail dont la sortie est écrite, dans dix jours."""
    partant = LocationBail(
        lot_id=lot.id,
        locataire_nom=nom,
        locataire_prenom=prenom,
        bailleur_id=bailleur_id,
        date_sortie_reelle=horloge.aujourd_hui() + timedelta(days=10),
        statut=StatutBail.en_cours_sortie,
    )
    s.add(partant)
    s.commit()
    return partant


def _bail_qui_attend(
    s, lot, nom, prenom, bailleur_id=None, partant=("Perrin", "Marc")
) -> LocationBail:
    """Un partant dont la sortie est écrite, et l'arrivant déjà saisi à sa suite."""
    jour = _bail_qui_finit(s, lot, *partant, bailleur_id).date_sortie_reelle
    arrivant = LocationBail(
        lot_id=lot.id,
        locataire_nom=nom,
        locataire_prenom=prenom,
        bailleur_id=bailleur_id,
        date_entree=jour + timedelta(days=1),
    )
    s.add(arrivant)
    s.commit()
    return arrivant


def _n_a_que_son_bail(s, qui: int, bail_ids: list[int], badges: list) -> None:
    assert {s.get(LocationBail, i).locataire_id for i in bail_ids} == {qui}
    assert lots_de(s, qui) == set()
    for badge in badges:
        s.refresh(badge)
        assert badge.user_id != qui


@pytest.mark.parametrize("en_place", [True, False])
@pytest.mark.parametrize("porte", ["bailleur", "fichier", "mes lots", "mes lots, trois baux"])
def test_elle_rejoint_son_bail_avant_son_jour(moteur, porte, en_place):
    """Quelqu'un d'autre vit encore là : elle a son bail, ni le lot ni ses badges."""
    with Session(moteur) as s:
        lots = [logement(s)]
        if "trois" in porte:
            lots += [logement(s, "14", TypeLot.cave), logement(s, "15", TypeLot.parking)]
        b = bailleur(s, *lots) if porte == "bailleur" else None
        baux = [_bail_qui_attend(s, lot, "Leroy", "Zoé", b).id for lot in lots]
        badges = [vigik_du_lot(s, lots[0], "V3")]
        if en_place:
            locataire(s, "Morel", "Anne", lots[0])
        ids = [lot.id for lot in lots]
    if porte.startswith("mes lots"):
        zoe, qui = _zoe(moteur)
        reponse = _demander(zoe, ids)
        assert reponse.status_code == 200, reponse.text
    else:
        with Session(moteur) as s:
            elle = nouveau(s)
            auto_match_pour_utilisateur(elle, s)
            s.commit()
            qui = elle.id
    with Session(moteur) as s:
        _n_a_que_son_bail(s, qui, baux, [s.merge(b) for b in badges])


def _passer(moteur, porte, lots, nom="Leroy", prenom="Zoé") -> int:
    """Cette personne s'inscrit, et passe par cette porte ; rend son numéro."""
    if porte == "mes lots":
        http, qui = _zoe(moteur, nom, prenom)
        _demander(http, lots)
        return qui
    with Session(moteur) as s:
        elle = locataire(s, nom, prenom, cree_le=horloge.maintenant())
        auto_match_pour_utilisateur(elle, s)
        s.commit()
        return elle.id


#: Le bail qui finit, qui d'autre est là ou attendu, et si elle le rejoint.
BAUX_QUI_FINISSENT = {
    "le sien, quelqu'un en place": (("Leroy", "Zoé"), "en place", True),
    "le sien, un suivant": (("Leroy", "Zoé"), "suivant", True),
    "même nom, personne d'autre": (("Leroy", "Marc"), None, True),
    "même nom, quelqu'un en place": (("Leroy", "Marc"), "en place", False),
    "même nom, un suivant": (("Leroy", "Marc"), "suivant", False),
    "autre nom, un suivant": (("Perrin", "Marc"), "suivant", False),
    "le sien, second prénom au bail, un suivant": (("Leroy", "Zoé Anne"), "suivant", True),
    "le sien, second prénom au bail, quelqu'un": (("Leroy", "Zoé Anne"), "en place", True),
    "le sien, second prénom abrégé, un suivant": (("Leroy", "Zoé A."), "suivant", True),
    "le sien et celui d'un autre, un suivant": (("Leroy", "Marc et Zoé"), "suivant", True),
    "celui d'un autre et le sien, un suivant": (("Leroy", "Zoé et Marc"), "suivant", True),
    #  Un trait d'union ne fait qu'un prénom, et le sien n'est pas le premier : un autre, peut-être.
    "prénom composé, un suivant": (("Leroy", "Zoé-Anne"), "suivant", False),
    "le sien en second, un suivant": (("Leroy", "Anne Zoé"), "suivant", False),
    #  Le bail ne dit pas lequel des deux : le conseil répond.
    "couple, un suivant": (("M. et Mme Leroy", None), "suivant", False),
    "couple et prénom, un suivant": (("M. et Mme Leroy", "Zoé"), "suivant", False),
    "initiale, un suivant": (("Leroy", "Z."), "suivant", False),
    "nom de naissance, un suivant": (("Leroy née Petit", "Zoé"), "suivant", False),
}


@pytest.mark.parametrize("porte", ["bailleur", "fichier", "mes lots"])
@pytest.mark.parametrize("quoi", BAUX_QUI_FINISSENT)
def test_un_bail_qui_finit(moteur, porte, quoi):
    partant, autre, rejoint = BAUX_QUI_FINISSENT[quoi]
    with Session(moteur) as s:
        lot = logement(s)
        b = bailleur(s, lot) if porte == "bailleur" else None
        if autre == "suivant":
            _bail_qui_attend(s, lot, "Durand", "Luc", b, partant)
        else:
            _bail_qui_finit(s, lot, *partant, b)
        if autre == "en place":
            locataire(s, "Morel", "Anne", lot)
        lot_id = lot.id
    qui = _passer(moteur, porte, {lot_id})
    with Session(moteur) as s:
        siens = s.exec(select(LocationBail.lot_id).where(LocationBail.locataire_id == qui)).all()
        assert siens == ([lot_id] if rejoint else [])
        assert rejoint or lots_de(s, qui) == set()


def _un_parent_attendu(s, lot, bailleur_id=None) -> None:
    """Marc Leroy a un compte, et un bail qui attend le départ du précédent."""
    suivant = _bail_qui_attend(s, lot, None, None, bailleur_id)
    suivant.locataire_id = locataire(s, "Leroy", "Marc").id
    s.add(suivant)
    s.commit()


@pytest.mark.parametrize("porte", ["bailleur", "fichier", "mes lots"])
@pytest.mark.parametrize("occupant", ["par son compte", "par un bail saisi"])
def test_le_foyer_se_juge_sur_ceux_qui_habitent(moteur, porte, occupant):
    """Quelqu'un de sa famille est attendu, mais un autre habite encore là : le conseil confirme."""
    with Session(moteur) as s:
        gestionnaire(s)
        lot = logement(s)
        b = bailleur(s, lot) if porte == "bailleur" else None
        _un_parent_attendu(s, lot, b)
        if occupant == "par son compte":
            locataire(s, "Morel", "Anne", lot)
        else:
            s.add(LocationBail(lot_id=lot.id, locataire_nom="Morel", locataire_prenom="Anne"))
            s.commit()
        badge_id, lot_id = vigik_du_lot(s, lot, "V5").id, lot.id
    qui = _passer(moteur, porte, {lot_id})
    with Session(moteur) as s:
        assert lots_de(s, qui) == set()
        assert s.get(Vigik, badge_id).user_id != qui
        #  L'alerte nomme qui habite là, pas qui est attendu.
        assert not any("Marc LEROY" in corps for corps in alertes(s))


def test_l_alerte_ne_dit_pas_loue_un_lot_promis(moteur):
    """Luc Durand est attendu : il n'y habite pas encore."""
    with Session(moteur) as s:
        gestionnaire(s)
        lot = logement(s)
        _bail_qui_attend(s, lot, "Durand", "Luc")
        lot_id = lot.id
    _passer(moteur, "mes lots", {lot_id})
    with Session(moteur) as s:
        (alerte,) = alertes(s)
        assert "Déjà loué ou promis à Luc DURAND : n° 12." in alerte


def test_personne_en_place_le_foyer_se_juge_sur_les_attendus(moteur):
    """Le précédent s'en va, et c'est quelqu'un de sa famille qu'on attend : rien à confirmer."""
    with Session(moteur) as s:
        lot = logement(s)
        _un_parent_attendu(s, lot)
        lot_id = lot.id
    qui = _passer(moteur, "mes lots", {lot_id})
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id}


def test_chaque_lot_se_juge_sur_les_siens(moteur):
    """Quelqu'un de sa famille habite le logement ; à la cave, personne, et un autre est attendu."""
    with Session(moteur) as s:
        lot, cave = _un_logement_et_une_cave(s)
        locataire(s, "Leroy", "Marc", lot)
        _bail_qui_attend(s, cave, "Durand", "Luc")
        confirment = a_confirmer(s, nouveau(s), [lot.id, cave.id])
        assert [p.nom for p in confirment] == ["Luc DURAND"]


@pytest.mark.parametrize("porte", ["bailleur", "fichier", "mes lots"])
def test_le_bail_qui_attend_un_autre_n_est_pas_le_sien(moteur, porte):
    with Session(moteur) as s:
        lot = logement(s)
        bail_id = _bail_qui_attend(
            s, lot, "Durand", "Leroy", bailleur(s, lot) if porte == "bailleur" else None
        ).id
        locataire(s, "Morel", "Anne", lot)
        lot_id = lot.id
    if porte == "mes lots":
        zoe, qui = _zoe(moteur)
        assert _demander(zoe, {lot_id}).status_code == 409
    else:
        with Session(moteur) as s:
            elle = nouveau(s)
            auto_match_pour_utilisateur(elle, s)
            s.commit()
            qui = elle.id
    with Session(moteur) as s:
        assert lots_de(s, qui) == set()
        assert s.get(LocationBail, bail_id).locataire_id is None


def test_meme_foyer_ne_donne_pas_le_lot_avant_le_jour(moteur, cs):
    """Le conseil répond avant elle : son bail la rejoint, le lot et le badge suivront."""
    with Session(moteur) as s:
        lot = logement(s)
        bail_id = _bail_qui_attend(s, lot, "Leroy", "Zoé").id
        badge = vigik_du_lot(s, lot, "V4")
        locataire(s, "Morel", "Anne", lot)
        qui = nouveau(s).id
    (cas,) = siens(cs, qui)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        _n_a_que_son_bail(s, qui, [bail_id], [s.merge(badge)])


@pytest.mark.parametrize("logements", [1, 2])
def test_meme_foyer_laisse_a_chacun_son_bail(moteur, cs, logements):
    """De la même famille que celui dont le bail porte le nom : elle a le logement, il garde son
    bail."""
    with Session(moteur) as s:
        lots = [logement(s, str(12 + i)) for i in range(logements)]
        bail = LocationBail(lot_id=lots[0].id, locataire_nom="Leroy", locataire_prenom="Marc")
        s.add(bail)
        s.commit()
        qui, bail_id, lot_id = nouveau(s).id, bail.id, lots[0].id
    (cas,) = siens(cs, qui)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id}
        bail = s.get(LocationBail, bail_id)
        assert (bail.locataire_id, bail.locataire_prenom) == (None, "Marc")


@pytest.mark.parametrize("prenom", ["Zoé", "Zoé Anne", "Marc et Zoé", "Marc", "Zoé-Anne"])
def test_la_trace_sans_bail_ne_double_pas_celle_du_bail(moteur, cs, prenom):
    """Son bail la rejoint : c'est lui qui le dit. Celui d'un autre de sa famille ne la dit pas."""
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Morel", "Anne", lot)
        s.add(LocationBail(lot_id=lot.id, locataire_nom="Leroy", locataire_prenom=prenom))
        s.commit()
        qui = nouveau(s).id
    cas = next(c for c in siens(cs, qui) if c["ancien"]["nom_affiche"] == "Anne MOREL")
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        bail = s.exec(select(LocationBail)).one()
        traces = s.exec(
            select(GesteBail.bail_id).where(
                GesteBail.geste == NatureGeste.locataire_inscrit.value,
                GesteBail.locataire_id == qui,
            )
        ).all()
        le_sien = prenom not in ("Marc", "Zoé-Anne")
        assert traces == ([bail.id] if le_sien else [None])
        assert (bail.locataire_id, bail.locataire_prenom) == (
            (qui, None) if le_sien else (None, prenom)
        )


@pytest.mark.parametrize("porte", ["fichier", "mes lots"])
@pytest.mark.parametrize("dit", ["Mme Leroy et M. Durand", "Leroy / Durand"])
def test_un_bail_a_deux_noms(moteur, cs, porte, dit):
    """La première inscrite prend le bail, et le nom saisi s'efface ; le conseil confirme le second
    (#4456), qui a le logement à côté d'elle."""
    with Session(moteur) as s:
        lot = logement(s)
        bail = LocationBail(lot_id=lot.id, locataire_nom=dit)
        s.add(bail)
        s.commit()
        lot_id, bail_id = lot.id, bail.id

    def elle_a_tout(s) -> bool:
        bail = s.get(LocationBail, bail_id)
        return (bail.locataire_id, bail.locataire_nom) == (elle, None) and lot_id in lots_de(
            s, elle
        )

    elle = _passer(moteur, porte, {lot_id})
    lui = _passer(moteur, porte, {lot_id}, "Durand", "Luc")
    with Session(moteur) as s:
        assert elle_a_tout(s)
        assert lots_de(s, lui) == set()
    (cas,) = siens(cs, lui)
    assert (cas["ancien"]["ref"], cas["a_decider"]) == (f"compte:{elle}", True)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        assert elle_a_tout(s)
        assert lots_de(s, lui) == {lot_id}
