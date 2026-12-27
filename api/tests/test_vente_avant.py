"""Ce que l'acheteur ne lit pas de ce qui s'est passé AVANT la vente, et ce que deux ans effacent
(#4129)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import select

from app.models.bailleur import GesteBail, NatureGeste
from app.models.core import StatutUtilisateur, TypeLien, UserLot
from app.models.ventes import VentePartie
from app.routers.bailleur.historique import historique_du_bailleur
from app.utils import horloge, taches
from app.utils.historique_bail import tracer
from app.utils.purge_ventes import ID_TACHE, effacer_les_ventes_echues
from app.utils.retour_lot import gestes_sans_bail
from app.utils.vente_acheteurs import acheteurs_sans_compte, confirmer_l_acheteur
from tests.aides_base import session_fk_fixture  # noqa: F401 — la fixture
from tests.aides_location import (
    conseil,
    lot_neuf,
    rattacher_au_lot,
)
from tests.aides_vente import (
    BAILLEUR,
    compte_de,
    lot_fixture,  # noqa: F401 — la fixture `lot`
    lot_loue,
    vendeur_fixture,  # noqa: F401 — la fixture `vendeur`
    vendre,
)


def test_sans_bail_seul_celui_qui_entre_par_la_vente_ne_lit_rien_d_avant(session, lot, vendeur):
    reste, tiers, acheteur = (
        compte_de(session, nom, BAILLEUR) for nom in ("Martin", "Durand", "Nouveau")
    )
    for compte in (reste, tiers):
        rattacher_au_lot(session, compte, lot, TypeLien.bailleur)
    locataire = compte_de(session, "Locataire", StatutUtilisateur.locataire)

    def noter(par, commentaire):
        session.add(
            GesteBail(
                lot_id=lot.id,
                bailleur_id=par.id,
                acteur_id=par.id,
                locataire_id=locataire.id,
                geste=NatureGeste.retire.value,
                commentaire=commentaire,
                le=horloge.maintenant(),
            )
        )
        session.commit()

    def lus(lecteur):
        faits = gestes_sans_bail(session, lot_ids=[lot.id], lecteur_id=lecteur.id)
        return {g.commentaire for g in faits}

    noter(reste, "a")
    noter(tiers, "b")
    vendre(session, [lot], [vendeur], [acheteur])
    assert [lus(c) for c in (reste, tiers, acheteur)] == [{"a", "b"}, {"a", "b"}, set()]
    #  Ni l'administration, ni un fichier, ni l'agence de l'acheteur n'ouvrent ce qui précède.
    relie_apres = compte_de(session, "Relié", BAILLEUR)
    rattacher_au_lot(session, relie_apres, lot, TypeLien.bailleur)
    assert lus(relie_apres) == set()
    noter(reste, "c")
    assert lus(acheteur) == lus(relie_apres) == {"c"}
    #  Celui qui rachète la part de l'autre n'entre pas : il lisait déjà tout.
    vendre(session, [lot], [tiers], [reste])
    assert (lus(reste), lus(acheteur)) == ({"a", "c"}, {"c"})
    #  Deux ans après, la vente ne dit plus qui est entré : chacun garde ses propres gestes.
    effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=2 * 365))
    assert (lus(reste), lus(acheteur)) == ({"a", "c"}, set())
    #  Le conseil et le locataire concerné lisent tout, à tout moment.
    assert {g.commentaire for g in gestes_sans_bail(session)} == {"a", "b", "c"}
    siens = gestes_sans_bail(session, locataire_id=locataire.id)
    assert {g.commentaire for g in siens} == {"a", "b", "c"}


def test_le_vendeur_qui_rachete_apres_un_acheteur_sans_compte_ne_lit_que_son_second_temps(
    session, lot, vendeur
):
    session.delete(session.exec(select(UserLot).where(UserLot.user_id == vendeur.id)).one())
    session.commit()
    bail = lot_loue(session, lot, vendeur)
    tracer(session, bail, NatureGeste.corrige, vendeur.id)
    vendre(session, [lot], [vendeur], [("Nouveau", "Zoé")])
    vendre(session, [lot], [], [vendeur])
    lus = [x.texte for x in historique_du_bailleur(bail.id, vendeur, session)]
    assert len(lus) == 1 and "corrigé" not in lus[0]


def test_la_reprise_confirmee_par_le_conseil_est_signee_du_conseil(session, lot):
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    lot_loue(session, lot, vendeur)
    vente = vendre(session, [lot], [vendeur], [("SCI Les Tilleuls", None)])
    acteur, gerant = conseil(session), compte_de(session, "Nouveau", BAILLEUR)
    (partie,) = acheteurs_sans_compte(session, vente.id)
    confirmer_l_acheteur(session, vente, partie.id, gerant, acteur)
    session.commit()
    repris = select(GesteBail).where(GesteBail.geste == NatureGeste.bailleur_inscrit.value)
    assert session.exec(repris).one().acteur_id == acteur.id


@pytest.mark.parametrize("loue", [False, True])
def test_le_bailleur_n_est_designe_que_si_le_lot_est_loue(session, loue):
    lot, vendeur = lot_neuf(session, "14"), compte_de(session, "Ancien", BAILLEUR)
    if loue:
        lot_loue(session, lot, vendeur)
    else:
        rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    vendre(session, [lot], [vendeur], [compte_de(session, "Nouveau")])
    achete = select(VentePartie).where(VentePartie.role == "acheteur")
    assert session.exec(achete).one().bailleur is loue


def test_l_effacement_des_ventes_est_une_tache_de_chaque_nuit():
    assert ID_TACHE in taches.TACHES_PERMANENTES


def test_l_echec_sur_les_notes_n_empeche_pas_d_effacer_les_noms(session, lot, vendeur, monkeypatch):
    from app.utils import purge_ventes

    def echouer(_session):
        raise RuntimeError("notes")

    monkeypatch.setattr(purge_ventes, "oublier_les_notes", echouer)
    vendre(session, [lot], [vendeur], [("Nouveau", "Zoé")])
    effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=2 * 365))
    assert session.exec(select(VentePartie)).all() == []
