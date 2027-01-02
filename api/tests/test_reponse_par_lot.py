"""« Mes lots » : une réponse à plusieurs lots se traite lot par lot (#4482).

- le lot libre se donne tout de suite ; la cave ou la place déjà louée, ou promise, attend le conseil ;
- le logement attend : tout ce qui est demandé avec attend aussi ;
- la réponse range chaque lot demandé dans une liste, et une seule ;
- tous les baux à ses nom et prénom la rejoignent, quelle que soit leur date ;
- après un accord du conseil, avec ou sans bail, le reste se demande encore.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.bailleur import GesteBail, LocationBail, NatureGeste
from app.models.core import Telecommande, TypeLot, Utilisateur, Vigik
from app.utils import horloge
from app.utils.auto_match_service import auto_match_pour_utilisateur
from app.utils.libelles_lot import nom_du_lot
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import vigik_du_lot
from tests.aides_lots_demandes import (
    bail_qui_attend,
    bail_qui_finit,
    demander,
    inscrite,
    n_a_que_son_bail,
    passer,
    proposes,
    un_logement_et_une_cave,
)
from tests.aides_second_locataire import (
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

ECRAN = "Deux locataires sur un même lot"
AU_FICHIER = "Admin › Imports"


def _bail(s, lot, nom, prenom, **champs) -> int:
    bail = LocationBail(lot_id=lot.id, locataire_nom=nom, locataire_prenom=prenom, **champs)
    s.add(bail)
    s.commit()
    return bail.id


def _louer_ou_promettre(s, lot, comment: str) -> None:
    """Luc Durand loue ce lot, ou y est attendu."""
    if comment == "louée":
        locataire(s, "Durand", "Luc", lot)
    else:
        bail_qui_attend(s, lot, "Durand", "Luc")


def _locataire_du(s, bail_id: int) -> int | None:
    return s.get(LocationBail, bail_id).locataire_id


# ── Une partie se donne, l'autre attend ────────────────────────────────────────


@pytest.mark.parametrize("comment", ["louée", "promise"])
def test_le_logement_libre_se_donne_et_la_cave_prise_attend(moteur, comment):
    with Session(moteur) as s:
        gestionnaire(s)
        lot, cave = un_logement_et_une_cave(s)
        _louer_ou_promettre(s, cave, comment)
        badge_id, lot_id, cave_id = vigik_du_lot(s, lot, "V12").id, lot.id, cave.id
    zoe, qui = inscrite(moteur)
    reponse = demander(zoe, {lot_id, cave_id})
    assert reponse.status_code == 200, reponse.text
    dit = reponse.json()
    assert [("12" in nom) for nom in dit["rattaches"]] == [True]
    assert [("14" in nom) for nom in dit["en_attente"]] == [True]
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id}
        assert s.get(Vigik, badge_id).user_id == qui
        #  L'alerte ne nomme que ce qui attend, et le geste qui le donne.
        (alerte,) = alertes(s)
        assert "n° 14" in alerte and "n° 12" not in alerte
        assert AU_FICHIER in alerte and ECRAN not in alerte
    assert proposes(zoe) == set(), "elle a répondu : on ne redemande pas"
    ajouter_au_fichier(moteur, qui, {cave_id})
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id, cave_id}


def test_son_bail_la_rejoint_et_la_cave_promise_attend(moteur):
    with Session(moteur) as s:
        gestionnaire(s)
        lot, cave = un_logement_et_une_cave(s)
        bail_id = _bail(s, lot, "Leroy", "Zoé")
        suivant_id = bail_qui_attend(s, cave, "Durand", "Luc").id
        lot_id, cave_id = lot.id, cave.id
    zoe, qui = inscrite(moteur)
    assert demander(zoe, {lot_id, cave_id}).status_code == 200
    with Session(moteur) as s:
        assert (_locataire_du(s, bail_id), _locataire_du(s, suivant_id)) == (qui, None)
        assert lots_de(s, qui) == {lot_id}
        assert len(alertes(s)) == 1


def test_un_lot_qui_attend_son_jour_ne_se_dit_pas_rattache(moteur):
    """Son bail attend le départ du précédent, et la cave attend le conseil : elle n'a encore rien."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        bail_id = bail_qui_attend(s, lot, "Leroy", "Zoé").id
        locataire(s, "Durand", "Luc", cave)
        badge, ids = vigik_du_lot(s, lot, "V12"), [lot.id, cave.id]
    zoe, qui = inscrite(moteur)
    reponse = demander(zoe, ids)
    assert reponse.status_code == 200, reponse.text
    dit = reponse.json()
    assert (dit["rattaches"], len(dit["en_attente"])) == ([], 1)
    with Session(moteur) as s:
        n_a_que_son_bail(s, qui, [bail_id], [s.merge(badge)])


#: Où la réponse range un lot, selon ce qu'il est pour elle.
LISTES = {"libre": "rattaches", "à l'entrée": "a_l_entree", "pris": "en_attente"}


@pytest.mark.parametrize(
    "etats",
    [
        ("libre", "libre"),
        ("à l'entrée",),
        ("à l'entrée", "pris"),
        ("à l'entrée", "libre"),
        ("à l'entrée", "pris", "libre"),
    ],
    ids=", ".join,
)
def test_chaque_lot_demande_est_dans_une_liste_et_une_seule(moteur, etats):
    """Un logement, une cave, une place. Ce que dit la réponse, l'alerte le dit aussi."""
    natures = (TypeLot.appartement, TypeLot.cave, TypeLot.parking)
    with Session(moteur) as s:
        gestionnaire(s)
        ids, attendu = [], {champ: [] for champ in LISTES.values()}
        for numero, nature, etat in zip(("12", "14", "15"), natures, etats):
            lot = logement(s, numero, nature)
            if etat == "pris":
                locataire(s, "Durand", "Luc", lot)
            elif etat == "à l'entrée":
                bail_qui_attend(s, lot, "Leroy", "Zoé")
            ids.append(lot.id)
            attendu[LISTES[etat]].append(nom_du_lot(lot, "fr"))
    zoe, _ = inscrite(moteur)
    reponse = demander(zoe, ids)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == attendu
    with Session(moteur) as s:
        (alerte,) = alertes(s, "Locataire rattaché sur sa déclaration")
    assert ("en a reçu les badges" in alerte) is ("à l'entrée" not in etats)
    assert ("à son entrée dans les lieux : n° 12." in alerte) is ("à l'entrée" in etats)


def test_logee_par_le_conseil_la_place_libre_se_donne_et_la_cave_prise_attend(moteur, cs):
    """Sans logement dans la réponse, chaque annexe se juge seule."""
    with Session(moteur) as s:
        gestionnaire(s)
        lot, cave = un_logement_et_une_cave(s)
        place = logement(s, "15", TypeLot.parking)
        locataire(s, "Morel", "Anne", lot)
        bail_qui_attend(s, cave, "Durand", "Luc")
        tc = Telecommande(code="T15", lot_id=place.id)
        s.add(tc)
        s.commit()
        lot_id, cave_id, place_id, tc_id = lot.id, cave.id, place.id, tc.id
    zoe, qui = inscrite(moteur)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(siens(cs, qui)[0])).status_code == 200
    assert demander(zoe, {cave_id, place_id}).status_code == 200
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id, place_id}
        assert s.get(Telecommande, tc_id).user_id == qui
        (alerte,) = alertes(s)
        assert "n° 14" in alerte and "n° 15" not in alerte


def test_le_refus_nomme_le_lot_pris(moteur):
    """Le logement est loué, la cave est libre : les deux attendent, un seul est pris."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        locataire(s, "Durand", "Luc", lot)
        ids = [lot.id, cave.id]
    dits = {}
    for langue in ("fr", "en"):
        zoe, _ = inscrite(moteur, langue=langue)
        reponse = demander(zoe, ids)
        assert reponse.status_code == 409
        dits[langue] = reponse.json()["detail"]
    assert dits == {
        "fr": "Déjà loué ou promis : lot n° 12. Le conseil syndical doit confirmer que vous le "
        "louez aussi.",
        "en": "Already let or promised: unit no. 12. The co-owners' council must confirm that you "
        "rent it too.",
    }


def test_les_memes_lots_dans_un_autre_ordre_ne_font_qu_une_alerte(moteur):
    with Session(moteur) as s:
        gestionnaire(s)
        lot, cave = un_logement_et_une_cave(s)
        locataire(s, "Durand", "Luc", lot)
        ids = [lot.id, cave.id]
    zoe, _ = inscrite(moteur)
    for lots in (ids, ids[::-1]):
        assert demander(zoe, lots).status_code == 409
    with Session(moteur) as s:
        assert len(alertes(s)) == 1


def test_le_logement_attend_et_tout_attend_avec_lui(moteur, cs):
    """La place est libre : elle attend l'accord du conseil, sa télécommande aussi, et le cas reste
    à l'écran."""
    with Session(moteur) as s:
        lot, place = logement(s), logement(s, "15", TypeLot.parking)
        locataire(s, "Durand", "Luc", lot)
        tc = Telecommande(code="T15", lot_id=place.id)
        s.add(tc)
        s.commit()
        ids, tc_id = [lot.id, place.id], tc.id
    zoe, qui = inscrite(moteur)
    assert demander(zoe, ids).status_code == 409
    with Session(moteur) as s:
        assert lots_de(s, qui) == set()
        assert s.get(Telecommande, tc_id).user_id is None
    assert len(siens(cs, qui)) == 1


def test_par_le_fichier_c_est_tout_ou_rien(moteur):
    """Personne n'a demandé la cave : rien ne se donne d'office tant qu'un lot est pris."""
    with Session(moteur) as s:
        _, cave = un_logement_et_une_cave(s)
        locataire(s, "Durand", "Luc", cave)
    qui = passer(moteur, "fichier", set())
    with Session(moteur) as s:
        assert lots_de(s, qui) == set()


# ── Ses baux, et ceux d'un parent ──────────────────────────────────────────────


@pytest.mark.parametrize("porte", ["bailleur", "fichier", "mes lots"])
@pytest.mark.parametrize("quelqu_un", [True, False])
def test_deux_baux_a_son_nom_la_rejoignent_tous_les_deux(moteur, porte, quelqu_un):
    """Deux entrées différentes, et aucune n'est venue : ni lot ni badge avant le jour."""
    with Session(moteur) as s:
        lots = un_logement_et_une_cave(s)
        b = bailleur(s, *lots) if porte == "bailleur" else None
        baux = [bail_qui_attend(s, lot, "Leroy", "Zoé", b) for lot in lots]
        baux[1].date_entree += timedelta(days=4)
        s.add(baux[1])
        s.commit()
        badge, ids = vigik_du_lot(s, lots[0], "V12"), [lot.id for lot in lots]
        if quelqu_un:
            locataire(s, "Morel", "Anne", lots[0])
        bail_ids = [b.id for b in baux]
    qui = passer(moteur, porte, ids)
    with Session(moteur) as s:
        n_a_que_son_bail(s, qui, bail_ids, [s.merge(badge)])


@pytest.mark.parametrize("porte", ["fichier", "mes lots"])
def test_deux_baux_deja_commences_donnent_leurs_deux_lots(moteur, porte):
    with Session(moteur) as s:
        lots = un_logement_et_une_cave(s)
        jour = horloge.aujourd_hui() - timedelta(days=300)
        bail_ids = [
            _bail(s, lot, "Leroy", "Zoé", date_entree=jour + timedelta(days=30 * i))
            for i, lot in enumerate(lots)
        ]
        ids = [lot.id for lot in lots]
    qui = passer(moteur, porte, ids)
    with Session(moteur) as s:
        assert [_locataire_du(s, i) for i in bail_ids] == [qui, qui]
        assert lots_de(s, qui) == set(ids)


def test_le_bail_d_un_parent_reste_au_parent_quand_elle_a_le_sien(moteur):
    """Un bail à ses nom et prénom, un autre à ceux de Marc : seul le sien la rejoint."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        sien, autre = _bail(s, lot, "Leroy", "Zoé"), _bail(s, cave, "Leroy", "Marc")
        ids = [lot.id, cave.id]
    qui = passer(moteur, "mes lots", ids)
    with Session(moteur) as s:
        assert (_locataire_du(s, sien), _locataire_du(s, autre)) == (qui, None)


def test_le_bail_d_un_parent_ne_se_prend_pas_sur_une_partie_de_la_reponse(moteur):
    """Deux parents, deux baux : aucun n'est le sien. Que la cave attende n'y change rien."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        de_marc = _bail(s, lot, "Leroy", "Marc")
        bail_qui_attend(s, cave, "Durand", "Luc", partant=("Leroy", "Lise"))
        ids, cave_id = [lot.id, cave.id], cave.id
    qui = passer(moteur, "mes lots", ids)
    with Session(moteur) as s:
        bail = s.get(LocationBail, de_marc)
        assert (bail.locataire_id, bail.locataire_prenom) == (None, "Marc")
        assert cave_id not in lots_de(s, qui)


@pytest.mark.parametrize("entree_connue", [True, False])
@pytest.mark.parametrize("porte", ["fichier", "mes lots"])
def test_son_bail_finit_et_le_suivant_est_a_elle(moteur, porte, entree_connue):
    """Elle habite là et y reste : le second bail attend son jour, pas elle."""
    with Session(moteur) as s:
        lot = logement(s)
        suivant = bail_qui_attend(s, lot, "Leroy", "Zoé", partant=("Leroy", "Zoé"))
        premier = s.exec(select(LocationBail).where(LocationBail.id != suivant.id)).one()
        if entree_connue:
            premier.date_entree = horloge.aujourd_hui() - timedelta(days=300)
            s.add(premier)
            s.commit()
        bail_ids, lot_id = [premier.id, suivant.id], lot.id
    qui = passer(moteur, porte, [lot_id])
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id}
        assert [_locataire_du(s, i) for i in bail_ids] == [qui, qui]


# ── Après l'accord du conseil ──────────────────────────────────────────────────


@pytest.mark.parametrize("attend", [False, True])
def test_logee_sous_bail_par_le_conseil_la_cave_se_demande_encore(moteur, cs, attend):
    """Son bail la rejoint par « Même foyer » : la cave se demande, une fois."""
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        locataire(s, "Morel", "Anne", lot)
        bail_id = (
            bail_qui_attend(s, lot, "Leroy", "Zoé").id if attend else _bail(s, lot, "Leroy", "Zoé")
        )
        cave_id = cave.id
    zoe, qui = inscrite(moteur)
    (cas,) = [c for c in siens(cs, qui) if c["ancien"]["nom_affiche"] == "Anne MOREL"]
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    with Session(moteur) as s:
        logement(s, "13")
        assert _locataire_du(s, bail_id) == qui
        #  C'est le conseil qui l'y a mise, et l'historique du bail le dit.
        (trace,) = s.exec(
            select(GesteBail).where(GesteBail.geste == NatureGeste.locataire_inscrit.value)
        ).all()
        assert (trace.bail_id, trace.locataire_id) == (bail_id, qui)
        assert trace.acteur_id not in (None, qui)
    assert proposes(zoe) == {cave_id}, "la cave seule : elle a son logement"
    assert demander(zoe, {cave_id}).status_code == 200
    with Session(moteur) as s:
        assert cave_id in lots_de(s, qui)
    assert proposes(zoe) == set()


@pytest.mark.parametrize("porte", ["bailleur", "mes lots"])
def test_un_bail_que_le_conseil_n_a_pas_lie_ferme_les_questions(moteur, porte):
    with Session(moteur) as s:
        lot, _ = un_logement_et_une_cave(s)
        b = bailleur(s, lot) if porte == "bailleur" else None
        bail_id, lot_id = _bail(s, lot, "Leroy", "Zoé", bailleur_id=b), lot.id
    zoe, qui = inscrite(moteur)
    if porte == "bailleur":
        with Session(moteur) as s:
            auto_match_pour_utilisateur(s.get(Utilisateur, qui), s)
            s.commit()
    else:
        assert demander(zoe, {lot_id}).status_code == 200
    with Session(moteur) as s:
        assert _locataire_du(s, bail_id) == qui
    assert proposes(zoe) == set()


def test_un_bail_de_plus_sans_le_conseil_referme_les_questions(moteur, cs):
    """Logée par le conseil, puis un bail saisi pour elle ailleurs : quelqu'un s'en occupe."""
    with Session(moteur) as s:
        lot, _ = un_logement_et_une_cave(s)
        place = logement(s, "15", TypeLot.parking)
        locataire(s, "Durand", "Luc", lot)
        place_id = place.id
    zoe, qui = inscrite(moteur)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(siens(cs, qui)[0])).status_code == 200
    assert place_id in proposes(zoe)
    with Session(moteur) as s:
        s.add(LocationBail(lot_id=place_id, locataire_id=qui))
        s.commit()
    assert proposes(zoe) == set()


# ── Ce que la validation annonce d'un logement promis ──────────────────────────


@pytest.mark.parametrize("porte", ["bailleur", "fichier"])
def test_un_logement_promis_s_annonce_promis(moteur, cs, porte):
    """« Mes lots » le refuserait : l'annonce nomme le geste qui l'y ajoute."""
    with Session(moteur) as s:
        gestionnaire(s)
        lot = logement(s)
        b = bailleur(s, lot) if porte == "bailleur" else None
        bail_qui_attend(s, lot, "Durand", "Luc", b)
        lot_id, qui = lot.id, nouveau(s, actif=False).id
    reponse = cs.post(f"/admin/comptes/{qui}/traiter", json={"action": "valider"})
    assert reponse.status_code == 200, reponse.text
    annonce = reponse.json()["annonce"]
    assert annonce == {
        "ton": "warning",
        "texte": "Compte activé — ⚠️ logement promis à Luc DURAND : s'il y habite aussi, un "
        "administrateur l'ajoute dans Admin › Imports.",
    }
    ajouter_au_fichier(moteur, qui, {lot_id})
    with Session(moteur) as s:
        assert lots_de(s, qui) == {lot_id}


@pytest.mark.parametrize("attendu", ["quelqu'un de sa famille", "personne"])
def test_un_logement_qu_elle_peut_declarer_ne_se_dit_pas_promis(moteur, cs, attendu):
    with Session(moteur) as s:
        lot, cave = un_logement_et_une_cave(s)
        if attendu == "personne":
            locataire(s, "Durand", "Luc", cave)
        else:
            bail = bail_qui_attend(s, lot, None, None)
            bail.locataire_id = locataire(s, "Leroy", "Marc").id
            s.add(bail)
            s.commit()
        qui = nouveau(s, actif=False).id
    reponse = cs.post(f"/admin/comptes/{qui}/traiter", json={"action": "valider"})
    assert reponse.status_code == 200, reponse.text
    texte = reponse.json()["annonce"]["texte"]
    assert "promis" not in texte and "« Mes lots »" in texte


def test_un_bail_qui_finit_seul_ne_promet_rien(moteur, cs):
    with Session(moteur) as s:
        bail_qui_finit(s, logement(s))
        qui = nouveau(s, actif=False).id
    reponse = cs.post(f"/admin/comptes/{qui}/traiter", json={"action": "valider"})
    assert reponse.status_code == 200, reponse.text
    assert "promis" not in reponse.json()["annonce"]["texte"]
