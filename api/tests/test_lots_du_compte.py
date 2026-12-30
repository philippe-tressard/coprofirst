"""Les lots d'un compte : rangés par lot, un lot une fois — même pour un lien en double (#3428).

`uq_user_lot` refuse deux liens d'un compte au même lot (#4368), mais une base qui en portait
déjà les garde, sans la contrainte (migration 0450). Avant #3428, le libellé des accès
(`routers/acces/vues.libelle_lots`) réécrivait la jointure et lisait le lot deux
fois, dans l'ordre rendu par la base.
"""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import text

from app.models.copropriete import Lot
from app.models.core import TypeLien, UserLot
from app.routers.acces.vues import AccesPorteur, acces_admin_out, libelle_lots
from app.routers.admin.fiches_assemblage import fiche_de_soi
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.lots_rattaches import lots_du_compte
from app.utils.porteurs_acces import lot_unique_de_nature
from app.utils.types_acces import TELECOMMANDE
from tests.aides_base import compte


def _lier(session, user, lot, *, actif=True):
    session.add(
        UserLot(user_id=user.id, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=actif)
    )


def _lier_en_double(session, user, lot):
    """Le second lien d'une base qui le portait avant la 0450 : l'unicité n'y est pas posée."""
    session.execute(text("alter table user_lot drop constraint uq_user_lot"))
    _lier(session, user, lot)
    _lier(session, user, lot)


def _compte_a_deux_parkings(session):
    user = compte(session, prefixe="lots-compte")
    p1 = Lot(numero="P1", type="parking")
    p2 = Lot(numero="P2", type="parking")
    clos = Lot(numero="P3", type="parking")
    session.add_all([p1, p2, clos])
    session.flush()
    #  Liens posés à rebours, le second en DOUBLE, plus un lien clos.
    _lier_en_double(session, user, p2)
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
    _lier_en_double(session, user, parking)
    _lier(session, user, appartement)
    session.commit()
    assert lot_unique_de_nature(session, TELECOMMANDE, user.id) == parking.id


def test_aucun_lot_rend_une_liste_vide(session):
    user = compte(session, prefixe="lots-compte")
    assert lots_du_compte(session, user.id) == []


def test_le_badge_d_un_autre_ne_dit_que_les_lots_en_commun(session):
    """Deux copropriétaires partagent P1 : celui qui n'a pas le badge en main lit P1, pas P2. Son
    porteur, et le conseil au parc, lisent les deux."""
    porteur, p1, _p2 = _compte_a_deux_parkings(session)
    autre = compte(session, prefixe="cotitulaire")
    _lier(session, autre, p1)
    session.commit()
    badge = TELECOMMANDE.modele(code="TC-1", user_id=porteur.id)
    session.add(badge)
    session.commit()

    def lu(lecteur):
        (vue,) = AccesPorteur.depuis(session, TELECOMMANDE, [badge], LANGUE_PAR_DEFAUT, lecteur)
        return vue.lot_libelle

    assert "P1" in lu(autre) and "P2" not in lu(autre)
    assert "P1" in lu(porteur) and "P2" in lu(porteur)
    (du_parc,) = acces_admin_out([badge], session, TELECOMMANDE, LANGUE_PAR_DEFAUT, autre)
    assert du_parc.lot_libelle == lu(porteur)

    #  Sa propre fiche suit la règle du porteur, pas celle du parc (#4026).
    (de_soi,) = fiche_de_soi(session, autre, LANGUE_PAR_DEFAUT).acces
    assert de_soi.lot_libelle == lu(autre)
