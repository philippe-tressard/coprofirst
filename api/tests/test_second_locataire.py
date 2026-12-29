"""Un second locataire sur le même logement : ce que le conseil en lit, et ses deux gestes (#4323)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.arrivees import ArriveeDeclaree
from app.models.bailleur import GesteBail, LocationBail, StatutBail
from app.models.core import (
    RoleUtilisateur,
    TypeLien,
    UserLot,
    Vigik,
)
from app.utils import horloge
from app.utils.depart_compte.regles import comptes_sans_lien, departs
from app.utils.rapprochement_noms import meme_famille
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import en_main, lot_neuf, vigik_du_lot
from tests.aides_second_locataire import (
    ROUTE,
    au_fichier,
    cs_fixture,  # noqa: F401 — la fixture `cs`
    lire,
    locataire,
    logement,
    refs,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")


@pytest.mark.parametrize(
    "un, autre, attendu",
    [
        ("Durand", "DURAND", True),
        ("Durand", "M. et Mme Durand", True),
        ("Martin-Durand", "Durand", True),
        ("Durand-Leroy", "Martin-Leroy", False),
        ("Durand", "Martin", False),
        ("M.", "Mme", False),
        (None, None, False),
    ],
)
def test_un_nom_de_famille_partage(un, autre, attendu):
    assert meme_famille(un, autre) is attendu


def test_le_meme_nom_confirme_le_foyer_sans_rien_demander(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Durand", "Luc", lot)
        locataire(s, "Durand", "Alice", lot, cree_le=horloge.maintenant())
    (cas,) = lire(cs)
    assert (cas["hypothese"], cas["a_decider"], cas["rattache"]) == ("meme_foyer", False, True)
    assert (cas["ancien"]["nom_affiche"], cas["nouveau"]["nom_affiche"]) == (
        "Luc DURAND",
        "Alice DURAND",
    )
    assert cas["proprietaire"] == "Paul MARTIN"
    #  Rien n'est attendu : la réponse n'a plus d'objet.
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 409


def test_un_nouvel_arrivant_remplace_et_un_autre_nom_se_demande(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Durand", "Luc", lot)
        qui = locataire(s, "Leroy", "Zoé", lot, cree_le=horloge.maintenant())
        ident = qui.id
    assert [c["hypothese"] for c in lire(cs)] == ["a_confirmer"]
    with Session(moteur) as s:
        s.add(ArriveeDeclaree(utilisateur_id=ident, emmenage=True))
        s.commit()
    (cas,) = lire(cs)
    assert (cas["hypothese"], cas["a_decider"]) == ("remplacement", True)


def test_deux_arrivants_de_la_meme_semaine_ne_se_remplacent_pas(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        for nom, jours in (("Durand", 6), ("Leroy", 2)):
            locataire(
                s, nom, "Luc", lot, cree_le=il_y_a_jours(jours), demarche_arrivant="nouvel_arrivant"
            )
    assert [c["hypothese"] for c in lire(cs)] == ["a_confirmer"]


@pytest.mark.parametrize("actif", [True, False])
def test_le_second_sans_lot_se_voit_des_son_inscription(moteur, cs, actif):
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Durand", "Luc", lot)
        locataire(s, "Leroy", "Zoé", cree_le=horloge.maintenant(), actif=actif)
    (cas,) = lire(cs)
    assert (cas["rattache"], cas["a_decider"]) == (False, True)
    assert (cas["nouveau"]["a_valider"], cas["nouveau"]["lots"]) == (not actif, [])
    reponse = cs.post(f"{ROUTE}/meme-foyer", json=refs(cas))
    assert reponse.status_code == (200 if actif else 409), reponse.text


def test_plusieurs_logements_ne_designent_personne_sauf_par_le_nom(moteur, cs):
    with Session(moteur) as s:
        un, autre = logement(s, "12"), logement(s, "14")
        locataire(s, "Durand", "Luc", un)
        locataire(s, "Morel", "Anne", autre)
        locataire(s, "Leroy", "Zoé", cree_le=horloge.maintenant())
    assert lire(cs) == []
    with Session(moteur) as s:
        locataire(s, "Morel", "Marc", cree_le=horloge.maintenant())
    (cas,) = lire(cs)
    assert (cas["ancien"]["nom_affiche"], cas["hypothese"]) == ("Anne MOREL", "meme_foyer")
    #  Du même nom, mais encore sans lot : le conseil a quelque chose à faire.
    assert cas["a_decider"]


def test_ni_un_seul_locataire_ni_un_aidant_ni_un_depart_deja_ecrit(moteur, cs):
    with Session(moteur) as s:
        lot, autre = logement(s, "12"), logement(s, "14")
        locataire(s, "Durand", "Luc", lot)
        #  La même personne, saisie par le conseil sans son compte.
        s.add(LocationBail(lot_id=lot.id, locataire_nom="Durand"))
        parti = locataire(s, "Morel", "Anne", autre)
        s.add(
            LocationBail(
                lot_id=autre.id,
                locataire_id=parti.id,
                date_sortie_reelle=horloge.aujourd_hui() + timedelta(days=10),
                statut=StatutBail.en_cours_sortie,
            )
        )
        locataire(s, "Leroy", "Zoé", autre)
        s.commit()
    assert lire(cs) == []


def test_confirmer_le_foyer_donne_le_lot_et_fait_taire_l_alerte(moteur, cs, caplog):
    with Session(moteur) as s:
        lot = logement(s)
        badge = vigik_du_lot(s, lot, "V1")
        locataire(s, "Durand", "Luc", lot)
        badge_du_second = vigik_du_lot(s, lot, "V2")
        second = locataire(s, "Leroy", "Zoé", cree_le=horloge.maintenant()).id
        badges, lot_id = (badge.id, badge_du_second.id), lot.id
        assert en_main(s, badge)[0]
    (cas,) = lire(cs)
    (apres,) = cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).json()
    assert (apres["hypothese"], apres["a_decider"], apres["rattache"]) == (
        "meme_foyer",
        False,
        True,
    )
    assert apres["decide_le"] and apres["decide_par"]
    assert "meme_foyer_confirme" in caplog.text and "Zoé" not in caplog.text
    with Session(moteur) as s:
        lien = s.exec(select(UserLot).where(UserLot.user_id == second)).one()
        assert (lien.lot_id, lien.type_lien, lien.actif) == (lot_id, TypeLien.locataire, True)
        #  Le premier garde le sien, le second reçoit celui qui restait.
        assert [s.get(Vigik, b).user_id == second for b in badges] == [False, True]
    #  Une décision ne se lit pas comme un lot rendu.
    assert cs.get("/bailleur/lots-rendus-du-conseil").json() == []


def test_la_decision_survit_a_l_inscription_de_celui_qu_on_avait_saisi(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Durand", "Luc", lot)
        s.add(LocationBail(lot_id=lot.id, locataire_nom="Leroy", locataire_prenom="Zoé"))
        s.commit()
    (cas,) = lire(cs)
    assert cas["nouveau"]["ref"].startswith("bail:")
    cs.post(f"{ROUTE}/meme-foyer", json=refs(cas))
    with Session(moteur) as s:
        bail = s.exec(select(LocationBail)).one()
        bail.locataire_id = locataire(s, "Leroy", "Zoé").id
        s.add(bail)
        s.commit()
    assert [c["a_decider"] for c in lire(cs)] == [False]


def test_le_depart_d_un_locataire_sans_bail(moteur, cs, caplog):
    """Le lot et les badges vont à celui qui reste ; le compte de l'autre suit les Départs ; son
    passage se lit à l'historique du lot."""
    with Session(moteur) as s:
        lot, cave = logement(s, "12"), lot_neuf(s, "40")
        au_fichier(s, cave)
        badge = vigik_du_lot(s, lot, "V1")
        parti = locataire(s, "Durand", "Luc", lot, cave).id
        reste = locataire(s, "Leroy", "Zoé", lot, cree_le=horloge.maintenant()).id
        ids = badge.id, lot.id, cave.id
    (cas,) = lire(cs)
    assert len(cas["ancien"]["lots"]) == 2 and len(cas["nouveau"]["lots"]) == 1
    hier = horloge.aujourd_hui() - timedelta(days=1)
    corps = {**refs(cas), "parti": cas["ancien"]["ref"], "date_sortie": str(hier)}
    reponse = cs.post(f"{ROUTE}/depart", json=corps)
    assert (reponse.status_code, reponse.json()) == (200, [])
    assert "depart_de_locataire" in caplog.text and "Durand" not in caplog.text
    with Session(moteur) as s:
        assert en_main(s, s.get(Vigik, ids[0])) == (True, None, reste)
        baux = s.exec(select(LocationBail).where(LocationBail.locataire_id == parti)).all()
        assert {b.lot_id for b in baux} == {ids[1], ids[2]}
        assert {(b.statut, b.date_sortie_reelle) for b in baux} == {(StatutBail.termine, hier)}
        assert departs(s)[parti] == hier and parti in comptes_sans_lien(s)
        assert reste not in comptes_sans_lien(s)
    assert cs.post(f"{ROUTE}/depart", json=corps).status_code == 409
    historique = {
        x["lot_nom"]: x["locataires"] for x in cs.get("/admin/locataires-successifs").json()
    }
    (du_logement,) = [suite for suite in historique.values() if len(suite) == 2]
    assert [(p["nom_affiche"], p["jusqu_au"], p["en_place"]) for p in du_logement] == [
        ("Zoé LEROY", None, True),
        ("Luc DURAND", str(hier), False),
    ]


def test_le_depart_passe_les_badges_au_bail_du_suivant(moteur, cs):
    """Les deux ont un bail, celui du second saisi par le conseil : c'est le PREMIER qui reste."""
    with Session(moteur) as s:
        lot = logement(s)
        badge = vigik_du_lot(s, lot, "V1")
        reste = locataire(s, "Durand", "Luc", lot).id
        entree = horloge.aujourd_hui() - timedelta(days=3)
        s.add(LocationBail(lot_id=lot.id, locataire_nom="Leroy", date_entree=entree))
        s.commit()
        ident = badge.id
    (cas,) = lire(cs)
    assert cas["hypothese"] == "remplacement"
    corps = {**refs(cas), "parti": cas["nouveau"]["ref"]}
    assert cs.post(f"{ROUTE}/depart", json=corps).json() == []
    with Session(moteur) as s:
        bail = s.exec(select(LocationBail)).one()
        assert (bail.statut, bail.date_sortie_reelle) == (StatutBail.termine, horloge.aujourd_hui())
        assert en_main(s, s.get(Vigik, ident))[2] == reste


def test_le_second_sans_lot_recoit_ce_que_le_premier_quitte(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        badge = vigik_du_lot(s, lot, "V1").id
        locataire(s, "Durand", "Luc", lot)
        reste = locataire(
            s, "Leroy", "Zoé", cree_le=horloge.maintenant(), demarche_arrivant="nouvel_arrivant"
        ).id
    (cas,) = lire(cs)
    assert (cas["hypothese"], cas["rattache"]) == ("remplacement", False)
    #  Celui qui n'a rien n'a rien à quitter.
    rien = cs.post(f"{ROUTE}/depart", json={**refs(cas), "parti": cas["nouveau"]["ref"]})
    assert rien.status_code == 409
    corps = {**refs(cas), "parti": cas["ancien"]["ref"]}
    assert cs.post(f"{ROUTE}/depart", json=corps).json() == []
    with Session(moteur) as s:
        assert en_main(s, s.get(Vigik, badge)) == (True, None, reste)


def test_un_depart_a_venir_et_un_inconnu_se_refusent(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Durand", "Luc", lot)
        locataire(s, "Leroy", "Zoé", lot, cree_le=horloge.maintenant())
    (cas,) = lire(cs)
    demain = str(horloge.aujourd_hui() + timedelta(days=1))
    corps = {**refs(cas), "parti": cas["ancien"]["ref"]}
    assert cs.post(f"{ROUTE}/depart", json={**corps, "date_sortie": demain}).status_code == 422
    assert cs.post(f"{ROUTE}/depart", json={**corps, "parti": "compte:9999"}).status_code == 409
    with Session(moteur) as s:
        assert s.exec(select(GesteBail)).all() == []


def test_le_foyer_se_reconnait_de_proche_en_proche(moteur, cs):
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Durand", "Luc", lot)
        locataire(s, "Durand", "Alice", lot)
        locataire(s, "Leroy", "Zoé", lot, cree_le=horloge.maintenant())
    a_dire = [c for c in lire(cs) if c["a_decider"]]
    assert len(a_dire) == 2
    apres = cs.post(f"{ROUTE}/meme-foyer", json=refs(a_dire[0])).json()
    assert len(apres) == 3 and not any(c["a_decider"] for c in apres)


def test_un_resident_ne_lit_ni_ne_decide_rien(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    assert http.get(ROUTE).status_code == 403
    assert http.get("/admin/locataires-successifs").status_code == 403
    corps = {"ancien": "compte:1", "nouveau": "compte:2", "parti": "compte:1"}
    assert http.post(f"{ROUTE}/depart", json=corps).status_code == 403
    assert http.post(f"{ROUTE}/meme-foyer", json=corps).status_code == 403


def test_l_historique_d_un_lot_dans_l_ordre(moteur, cs):
    with Session(moteur) as s:
        lot, sans_histoire = logement(s, "12"), logement(s, "14")
        jour = horloge.aujourd_hui()

        def bail(nom, debut, fin=None):
            s.add(
                LocationBail(
                    lot_id=lot.id,
                    locataire_nom=nom,
                    date_entree=jour - timedelta(days=debut),
                    date_sortie_reelle=jour - timedelta(days=fin) if fin else None,
                    statut=StatutBail.termine if fin else StatutBail.actif,
                )
            )

        bail("Durand", 900, 600)
        #  Ressaisi : un seul passage.
        bail("Leroy", 590, 300)
        bail("Leroy", 300, 100)
        bail("Morel", 90)
        s.add(LocationBail(lot_id=sans_histoire.id, locataire_nom="Martin"))
        s.commit()
    (lu,) = cs.get("/admin/locataires-successifs").json()
    jours = [(p["nom_affiche"], p["depuis"], p["jusqu_au"]) for p in lu["locataires"]]
    assert jours == [
        ("MOREL", str(jour - timedelta(days=90)), None),
        ("LEROY", str(jour - timedelta(days=590)), str(jour - timedelta(days=100))),
        ("DURAND", str(jour - timedelta(days=900)), str(jour - timedelta(days=600))),
    ]
