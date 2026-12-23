"""Les badges sous chaque bail, et ceux « chez le locataire » qu'aucun bail n'a remis (#3955).

- le conseil et le bailleur lisent les badges du LOT de chaque bail en cours, d'une lecture ;
- un badge marqué « chez le locataire » avant le bail se remet et se rend : il était refusé,
  « déjà affecté à un autre bail » ;
- jamais celui d'un AUTRE lot, ni un identifiant étranger glissé dans le corps ;
- le nombre de requêtes ne dépend pas du nombre de baux.
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import event

from app.models.core import TypeLien, Vigik
from app.routers.bailleur.acces import (
    TransfertAccesIn,
    acces_des_baux,
    acces_du_bail,
    recuperer_acces,
    transferer_acces,
)
from app.routers.bailleur.acces_conseil import (
    acces_des_baux_du_conseil,
    remettre_acces,
    rendre_acces,
)
from app.routers.bailleur.arrivants import terminer_arrivant
from app.routers.bailleur.baux import supprimer_bail
from app.routers.bailleur.commun import BailTerminer
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi, conseil, lot_neuf, rattacher_au_lot


def _vigik(session, lot, code: str, **champs):
    badge = Vigik(code=code, lot_id=lot.id, **champs)
    session.add(badge)
    session.commit()
    session.refresh(badge)
    return badge


def _bailleur(session, lot):
    proprio = compte(session, prefixe="bailleur")
    rattacher_au_lot(session, proprio, lot, TypeLien.propriétaire)
    return proprio


def _codes(servis):
    return {s.bail_id: [a.code for a in s.acces] for s in servis}


def test_chaque_bail_porte_les_badges_de_son_lot(session):
    cs = conseil(session)
    a, b = lot_neuf(session, "51"), lot_neuf(session, "52")
    proprio = _bailleur(session, b)
    _vigik(session, a, "V-51")
    _vigik(session, b, "V-52")
    bail_a, bail_b = arrivant_saisi(session, cs, a), arrivant_saisi(session, cs, b)

    assert _codes(acces_des_baux_du_conseil(cs, session)) == {
        bail_a.id: ["V-51"],
        bail_b.id: ["V-52"],
    }
    #  Le bailleur : les siens seulement.
    assert _codes(acces_des_baux(proprio, session)) == {bail_b.id: ["V-52"]}


def test_un_badge_chez_le_locataire_sans_bail_se_rend_et_se_remet(session):
    cs = conseil(session)
    lot = lot_neuf(session, "53")
    rendu = _vigik(session, lot, "V-53", chez_locataire=True)
    remis = _vigik(session, lot, "V-54", chez_locataire=True)
    bail = arrivant_saisi(session, cs, lot)
    (servi,) = acces_des_baux_du_conseil(cs, session)
    assert all(x.eligible_transfert and x.motif_non_eligible is None for x in servi.acces)

    rendre_acces(bail.id, TransfertAccesIn(vigik_ids=[rendu.id]), cs, session)
    remettre_acces(bail.id, TransfertAccesIn(vigik_ids=[remis.id]), cs, session)
    session.refresh(rendu)
    session.refresh(remis)
    assert (rendu.chez_locataire, rendu.bail_id) == (False, None)
    assert (remis.chez_locataire, remis.bail_id) == (True, bail.id)


def test_tout_recuperer_reprend_ce_que_l_ecran_montre_chez_ce_locataire(session):
    """#3962 : le badge du bail et celui du lot sans bail ; jamais celui d'un autre bail."""
    cs = conseil(session)
    un, deux = lot_neuf(session, "61"), lot_neuf(session, "62")
    proprio = _bailleur(session, un)
    rattacher_au_lot(session, proprio, deux, TypeLien.propriétaire)
    bail, autre = arrivant_saisi(session, cs, un), arrivant_saisi(session, cs, deux)
    ailleurs = _vigik(session, un, "V-60", chez_locataire=True, bail_id=autre.id)
    sans_bail_ailleurs = _vigik(session, deux, "V-63", chez_locataire=True)

    #  Rien à reprendre : la réponse est vide, l'écran ne peut pas dire « récupérés ».
    assert recuperer_acces(bail.id, TransfertAccesIn(), proprio, session) == []

    _vigik(session, un, "V-61", chez_locataire=True, bail_id=bail.id)
    _vigik(session, un, "V-62", chez_locataire=True)
    rendus = recuperer_acces(bail.id, TransfertAccesIn(), proprio, session)
    assert {a.code for a in rendus} == {"V-61", "V-62"}
    for badge, tenu_par in ((ailleurs, autre.id), (sans_bail_ailleurs, None)):
        session.refresh(badge)
        assert (badge.chez_locataire, badge.bail_id) == (True, tenu_par)


@pytest.mark.parametrize("geste", ["fin", "suppression"])
def test_le_badge_sans_bail_revient_a_la_fin_du_bail_pas_a_sa_suppression(session, geste):
    """À la fin, le locataire part : le badge remis avant son bail revient aussi (#3958).

    Supprimer un bail corrige une saisie : seuls ses propres badges reviennent."""
    cs = conseil(session)
    lot = lot_neuf(session, "64")
    bail = arrivant_saisi(session, cs, lot)
    du_bail = _vigik(session, lot, "V-64", chez_locataire=True, bail_id=bail.id)
    sans_bail = _vigik(session, lot, "V-65", chez_locataire=True)

    if geste == "fin":
        terminer_arrivant(bail.id, BailTerminer(date_sortie_reelle=date(2027, 1, 1)), cs, session)
    else:
        supprimer_bail(bail.id, cs, session)
    for badge, chez in ((du_bail, False), (sans_bail, geste == "suppression")):
        session.refresh(badge)
        assert (badge.chez_locataire, badge.bail_id) == (chez, None)


def test_le_badge_d_un_autre_lot_reste_a_son_locataire(session):
    """Le bailleur a deux lots loués : le badge « hors bail » du second n'est pas au premier."""
    cs = conseil(session)
    un, deux, tiers = (lot_neuf(session, n) for n in ("55", "56", "57"))
    proprio = _bailleur(session, un)
    rattacher_au_lot(session, proprio, deux, TypeLien.propriétaire)
    autre_lot = _vigik(session, deux, "V-56", chez_locataire=True)
    etranger = _vigik(session, tiers, "V-57", chez_locataire=True)
    bail = arrivant_saisi(session, cs, un)

    motifs = {x.code: x.motif_non_eligible for x in acces_du_bail(bail.id, proprio, session)}
    assert motifs["V-56"] == "Déjà affecté à un autre bail"
    choix = TransfertAccesIn(vigik_ids=[autre_lot.id, etranger.id])
    assert recuperer_acces(bail.id, choix, proprio, session) == []
    with pytest.raises(HTTPException):
        transferer_acces(bail.id, choix, proprio, session)
    session.rollback()

    #  Le conseil, sur un lot sans copropriétaire : même refus.
    bail_cs = arrivant_saisi(session, cs, lot_neuf(session, "58"))
    assert rendre_acces(bail_cs.id, choix, cs, session) == []
    assert remettre_acces(bail_cs.id, choix, cs, session) == []
    for badge in (autre_lot, etranger):
        session.refresh(badge)
        assert badge.chez_locataire and badge.bail_id is None


def test_un_ancien_proprietaire_ne_reprend_pas_le_badge(session):
    """Le lot a changé de mains, le bail est resté au nom du vendeur : le badge n'est plus le sien."""
    cs = conseil(session)
    lot = lot_neuf(session, "59")
    vendeur = _bailleur(session, lot)
    badge = _vigik(session, lot, "V-59", chez_locataire=True)
    bail = arrivant_saisi(session, cs, lot)
    for lien in vendeur.user_lots:
        lien.actif = False
        session.add(lien)
    session.commit()

    assert _codes(acces_des_baux(vendeur, session)) == {bail.id: []}
    choix = TransfertAccesIn(vigik_ids=[badge.id])
    assert recuperer_acces(bail.id, choix, vendeur, session) == []


def test_la_lecture_groupee_ne_relit_pas_par_bail(session):
    cs = conseil(session)

    def requetes() -> int:
        vues = []
        moteur = session.get_bind()

        def _noter(*args):
            vues.append(args[2])

        session.expire_all()
        cs.id
        event.listen(moteur, "before_cursor_execute", _noter)
        try:
            acces_des_baux_du_conseil(cs, session)
        finally:
            event.remove(moteur, "before_cursor_execute", _noter)
        return len(vues)

    def ajouter(numeros):
        for n in numeros:
            lot = lot_neuf(session, str(n))
            _vigik(session, lot, f"V-{n}")
            arrivant_saisi(session, cs, lot)

    ajouter([60])
    un = requetes()
    ajouter(range(61, 66))
    assert requetes() == un
