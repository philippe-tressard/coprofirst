"""Le départ d'un locataire remplacé (#4323) : ce qu'il refuse, ce qu'il écrit, et quand cela s'efface."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.acces import RemiseAcces
from app.models.bailleur import GesteBail, LocationBail, RemiseObjet, StatutBail
from app.models.core import (
    UserLot,
    Vigik,
)
from app.models.ventes import Vente
from app.utils import horloge
from app.utils.echeance_contrat import ajouter_mois
from app.utils.historique_bail import tracer_creation
from app.utils.purge_historique_bail import purger_historique_bail
from app.utils.second_locataire.gestes import DEPART_AVANT_L_ARRIVEE
from app.utils.suppression_compte import supprimer_compte
from app.utils.vente_annulation import _bail_retouche
from tests.aides_http import (
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import bail_de, en_main, lot_neuf, vigik_du_lot
from tests.aides_second_locataire import (
    IL_Y_A_LONGTEMPS,
    ROUTE,
    cs_fixture,  # noqa: F401 — la fixture `cs`
    lire,
    locataire,
    logement,
    refs,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")


def _depart_sans_bail(moteur, cs, jour):
    """Luc, sans bail, part ce jour-là ; Zoé reste. Rend le bail écrit, le badge et Zoé."""
    with Session(moteur) as s:
        lot = logement(s)
        badge = vigik_du_lot(s, lot, "V1").id
        parti = locataire(s, "Durand", "Luc", lot).id
        reste = locataire(s, "Leroy", "Zoé", lot, cree_le=horloge.maintenant()).id
    (cas,) = lire(cs)
    corps = {**refs(cas), "parti": cas["ancien"]["ref"], "date_sortie": str(jour)}
    assert cs.post(f"{ROUTE}/depart", json=corps).status_code == 200
    with Session(moteur) as s:
        bail = s.exec(select(LocationBail).where(LocationBail.locataire_id == parti)).one().id
    return bail, badge, parti, reste


@pytest.mark.parametrize("dernier_geste_apres_la_sortie", [0, 40])
def test_le_bail_ecrit_au_depart_s_efface_trois_ans_apres_lui_seul(
    moteur, cs, dernier_geste_apres_la_sortie
):
    """La politique annonce trois ans pour un lot loué sans bail ; un vrai bail, lui, reste."""
    sortie = horloge.aujourd_hui()
    bail, badge, _, reste = _depart_sans_bail(moteur, cs, sortie)
    with Session(moteur) as s:
        vrai = LocationBail(
            lot_id=lot_neuf(s, "90").id,
            locataire_nom="Martin",
            date_sortie_reelle=sortie,
            statut=StatutBail.termine,
        )
        s.add(vrai)
        s.flush()
        tracer_creation(s, vrai, None)
        #  Un objet et un badge qui citeraient encore le bail ne bloquent pas l'effacement.
        s.add(RemiseObjet(bail_id=bail, libelle="Clé"))
        v = s.get(Vigik, badge)
        v.bail_id = bail
        for g in s.exec(select(GesteBail)).all():
            g.le = horloge.maintenant() + timedelta(days=dernier_geste_apres_la_sortie)
            s.add(g)
        for r in s.exec(select(RemiseAcces)).all():
            r.le = horloge.maintenant()
            s.add(r)
        s.add(v)
        s.commit()
        vrai_id = vrai.id
        echeance = ajouter_mois(sortie + timedelta(days=dernier_geste_apres_la_sortie), 36)
        purger_historique_bail(s, echeance - timedelta(days=1))
        assert s.get(LocationBail, bail) and s.exec(select(GesteBail)).all()
        purger_historique_bail(s, echeance)
        assert set(s.exec(select(LocationBail.id)).all()) == {vrai_id}
        assert s.exec(select(RemiseObjet)).all() == s.exec(select(GesteBail)).all() == []
        assert en_main(s, s.get(Vigik, badge)) == (True, None, reste)
        assert [lien.user_id for lien in s.exec(select(UserLot).where(UserLot.actif)).all()] == [
            reste
        ]
    #  Le lot n'a plus de locataire parti ; le vrai bail terminé se lit toujours.
    lus = cs.get("/admin/locataires-successifs")
    assert lus.status_code == 200
    assert [[p["nom_affiche"] for p in x["locataires"]] for x in lus.json()] == [["MARTIN"]]


def test_le_compte_supprime_l_historique_ne_garde_aucun_nom(moteur, cs):
    _, _, parti, _ = _depart_sans_bail(moteur, cs, horloge.aujourd_hui())
    with Session(moteur) as s:
        supprimer_compte(s, parti)
        s.commit()
    reponse = cs.get("/admin/locataires-successifs")
    noms = [p["nom_affiche"] for x in reponse.json() for p in x["locataires"]]
    assert noms == ["Zoé LEROY", "Ancien résident"]
    assert "DURAND" not in reponse.text.upper()


def test_un_compte_ferme_n_est_pas_un_compte_a_valider(moteur, cs):
    """Désactivé, il n'est plus dans la file : le conseil doit pouvoir enregistrer son départ."""
    with Session(moteur) as s:
        lot = logement(s)
        locataire(s, "Durand", "Luc", lot)
        ferme = locataire(s, "Leroy", "Zoé", actif=False, decision_compte_le=IL_Y_A_LONGTEMPS)
        bail_de(s, ferme, lot, date_entree=horloge.aujourd_hui() - timedelta(days=5))
    (cas,) = lire(cs)
    assert (cas["nouveau"]["nom_affiche"], cas["nouveau"]["a_valider"]) == ("Zoé LEROY", False)
    corps = {**refs(cas), "parti": cas["nouveau"]["ref"]}
    assert cs.post(f"{ROUTE}/depart", json=corps).json() == []


def test_un_depart_ne_precede_pas_l_arrivee(moteur, cs):
    entree = horloge.aujourd_hui() - timedelta(days=100)
    with Session(moteur) as s:
        lot = logement(s)
        bail_de(s, locataire(s, "Durand", "Luc", lot), lot, date_entree=entree)
        locataire(s, "Leroy", "Zoé", lot, cree_le=horloge.maintenant())
    (cas,) = lire(cs)
    parti = next(
        p["ref"] for p in (cas["ancien"], cas["nouveau"]) if p["nom_affiche"] == "Luc DURAND"
    )
    corps = {**refs(cas), "parti": parti, "date_sortie": str(entree - timedelta(days=1))}
    refus = cs.post(f"{ROUTE}/depart", json=corps)
    assert (refus.status_code, refus.json()["detail"]) == (422, DEPART_AVANT_L_ARRIVEE)
    assert cs.post(f"{ROUTE}/depart", json={**corps, "date_sortie": str(entree)}).json() == []


def test_l_arrivee_ne_vient_pas_du_bail_d_un_autre_logement(moteur, cs):
    with Session(moteur) as s:
        lot, ailleurs = logement(s), lot_neuf(s, "90")
        luc = locataire(s, "Durand", "Luc", lot)
        bail_de(s, luc, ailleurs, date_entree=horloge.aujourd_hui() - timedelta(days=4000))
        locataire(s, "Leroy", "Zoé", lot, cree_le=horloge.maintenant())
        lot_id, luc_id = lot.id, luc.id
    (cas,) = lire(cs)
    corps = {**refs(cas), "parti": f"compte:{luc_id}"}
    assert cs.post(f"{ROUTE}/depart", json=corps).status_code == 200
    with Session(moteur) as s:
        ecrit = s.exec(select(LocationBail).where(LocationBail.lot_id == lot_id)).one()
        assert (ecrit.date_entree, ecrit.statut) == (None, StatutBail.termine)


def test_le_meme_foyer_n_empeche_pas_d_annuler_une_vente(moteur, cs):
    """Il se dit sur le bail sans rien y changer (`vente_annulation._GESTES_NEUTRES`)."""
    with Session(moteur) as s:
        lot = logement(s)
        bail = bail_de(s, locataire(s, "Durand", "Luc", lot), lot).id
        locataire(s, "Leroy", "Zoé", lot)
    (cas,) = lire(cs)
    assert cs.post(f"{ROUTE}/meme-foyer", json=refs(cas)).status_code == 200
    vente = Vente(enregistree_le=horloge.maintenant() - timedelta(hours=1))
    with Session(moteur) as s:
        assert [g.geste for g in s.exec(select(GesteBail)).all()] == ["meme_foyer"]
        assert not _bail_retouche(s, bail, vente)
