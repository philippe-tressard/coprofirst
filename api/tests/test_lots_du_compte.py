"""Les lots d'un compte : rangés par lot, un lot une fois — même pour un lien en double (#3428).

`user_lot` n'a pas de contrainte d'unicité sur (compte, lot) : deux liens actifs
vers le même lot sont possibles. Avant #3428, le libellé des accès
(`routers/acces/vues.libelle_lots`) réécrivait la jointure et lisait le lot deux
fois, dans l'ordre rendu par la base.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.models.copropriete import Lot
from app.models.core import TypeLien, UserLot
from app.routers.acces.vues import libelle_lots
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.lots_rattaches import lots_du_compte
from app.utils.porteurs_acces import lot_unique_de_nature
from app.utils.types_acces import TELECOMMANDE
from tests.aides_base import compte


def _lier(session, user, lot, *, actif=True):
    session.add(
        UserLot(user_id=user.id, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=actif)
    )


def _compte_a_deux_parkings(session):
    user = compte(session, prefixe="lots-compte")
    p1 = Lot(numero="P1", type="parking")
    p2 = Lot(numero="P2", type="parking")
    clos = Lot(numero="P3", type="parking")
    session.add_all([p1, p2, clos])
    session.flush()
    #  Liens posés à rebours, le second en DOUBLE, plus un lien clos.
    _lier(session, user, p2)
    _lier(session, user, p2)
    _lier(session, user, p1)
    _lier(session, user, clos, actif=False)
    session.commit()
    return user, p1, p2


def test_un_lot_une_fois_range_par_lot(session):
    user, p1, p2 = _compte_a_deux_parkings(session)
    assert [lot.id for lot in lots_du_compte(session, user.id)] == sorted([p1.id, p2.id])


def test_le_libelle_des_acces_ne_repete_pas_un_lien_en_double(session):
    user, p1, p2 = _compte_a_deux_parkings(session)
    objet = SimpleNamespace(lot_id=None, user_id=user.id)
    libelle = libelle_lots(session, TELECOMMANDE, objet, LANGUE_PAR_DEFAUT)
    assert libelle is not None
    assert libelle.count("P2") == 1 and libelle.index("P1") < libelle.index("P2"), libelle


def test_un_seul_lot_de_sa_nature_malgre_un_lien_en_double(session):
    user = compte(session, prefixe="lots-compte")
    parking = Lot(numero="P9", type="parking")
    appartement = Lot(numero="A9", type="appartement")
    session.add_all([parking, appartement])
    session.flush()
    _lier(session, user, parking)
    _lier(session, user, parking)
    _lier(session, user, appartement)
    session.commit()
    assert lot_unique_de_nature(session, TELECOMMANDE, user.id) == parking.id


def test_aucun_lot_rend_une_liste_vide(session):
    user = compte(session, prefixe="lots-compte")
    assert lots_du_compte(session, user.id) == []
