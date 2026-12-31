"""Deux porteurs au même nom affiché ne sont pas un seul porteur (#4424).

Le tableau des badges se plie par porteur : `porteur_cle` dit au client lesquels vont ensemble,
le nom restant le libellé. La clé sépare des homonymes sans couper en deux une personne — ses
lots, ou son compte en double sur un même lot.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, StatutAcces
from app.models.prestataires import Prestataire
from app.utils.porteurs_acces import colonne_porteurs
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_badges import _badge, _copro_du_fichier, _lier, _lot
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`


def _anne(session):
    return compte(session, prenom="Anne", nom="Durand")


def _lues(session, *badges):
    colonne = colonne_porteurs(session, badges)
    return [colonne[b.id] for b in badges]


def test_deux_homonymes_ont_chacun_leur_cle(session):
    badges = []
    for numero in ("1901", "1902"):
        lot = _lot(session, VIGIK, numero)
        _lier(session, _anne(session), lot)
        badges.append(_badge(session, VIGIK, code=f"V{numero}", lot=lot))

    une, autre = _lues(session, *badges)
    assert une.nom == autre.nom == "Anne DURAND"
    assert une.rang == autre.rang
    assert une.cle != autre.cle


def test_une_personne_et_ses_lots_n_ont_qu_une_cle_et_le_menage_la_sienne(session):
    anne = _anne(session)
    paul = compte(session, prenom="Paul", nom="Durand")
    lots = [_lot(session, VIGIK, n) for n in ("1901", "1902", "1903")]
    for lot in lots:
        _lier(session, anne, lot)
    _lier(session, paul, lots[2])

    un, deux, menage = _lues(
        session, *(_badge(session, VIGIK, code=f"V{lot.numero}", lot=lot) for lot in lots)
    )
    assert un.cle == deux.cle
    #  « Anne, Paul » n'est pas « Anne » : deux porteurs à l'écran, deux clés.
    assert menage.nom != un.nom and menage.cle != un.cle


def test_un_compte_en_double_sur_un_lot_reste_une_seule_personne(session):
    """Le même nom ET un lot en commun : un foyer, pas une homonymie (`utils/homonymes`)."""
    commun, seul = _lot(session, VIGIK, "1901"), _lot(session, VIGIK, "1902")
    premier, double = _anne(session), _anne(session)
    _lier(session, premier, commun)
    _lier(session, double, commun)
    _lier(session, double, seul)

    sur_le_commun, sur_le_seul = _lues(
        session,
        _badge(session, VIGIK, code="V1", lot=commun),
        _badge(session, VIGIK, code="V2", lot=seul),
    )
    assert sur_le_commun.cle == sur_le_seul.cle


def test_sans_compte_le_fichier_des_lots_reunit_la_personne(session):
    """Comme les fiches du conseil (`noms.cle_de_personne`) ; un compte au même nom est à part."""
    lots = [_lot(session, VIGIK, n) for n in ("1901", "1902")]
    _copro_du_fichier(session, "DURAND Anne", *lots)
    du_compte = _lot(session, VIGIK, "1903")
    _lier(session, _anne(session), du_compte)

    un, deux, inscrite = _lues(
        session,
        *(_badge(session, VIGIK, code=f"V{lot.numero}", lot=lot) for lot in [*lots, du_compte]),
    )
    assert un.nom == deux.nom == inscrite.nom == "Anne DURAND"
    assert un.cle == deux.cle
    assert inscrite.cle != un.cle


def test_sans_personne_le_stock_et_l_inconnu_ont_leur_cle(session):
    entreprises = [Prestataire(nom="Ascenseurs Exemple", specialite="x") for _ in range(2)]
    session.add_all(entreprises)
    session.commit()
    badges = [
        _badge(session, VIGIK, code="S1"),
        _badge(session, VIGIK, code="S2"),
        _badge(session, VIGIK, code="P1", statut=StatutAcces.perdu),
        _badge(session, VIGIK, code="E1"),
        _badge(session, VIGIK, code="E2"),
    ]
    for badge, entreprise in zip(badges[3:], entreprises, strict=True):
        badge.prestataire_id = entreprise.id
    session.commit()

    s1, s2, perdu, e1, e2 = _lues(session, *badges)
    assert s1.cle == s2.cle
    assert len({s1.cle, perdu.cle, e1.cle, e2.cle}) == 4


@pytest.mark.parametrize("premiere", [VIGIK, TELECOMMANDE], ids=["vigik", "telecommande"])
def test_la_cle_se_compare_d_une_liste_a_l_autre(moteur, premiere):
    """L'écran mêle les deux listes : la clé ne dépend pas de celle qui la porte."""
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    seconde = TELECOMMANDE if premiere is VIGIK else VIGIK
    with Session(moteur) as s:
        anne, homonyme = _anne(s), _anne(s)
        _badge(s, premiere, code="A1", detenteur=anne)
        _badge(s, premiere, code="H1", detenteur=homonyme)
        _badge(s, seconde, code="A2", detenteur=anne)

    lus = {
        a["code"]: a["porteur_cle"]
        for liste in ("vigiks", "telecommandes")
        for a in http.get(f"/acces/admin/{liste}").json()
    }
    assert lus["A1"] == lus["A2"] != lus["H1"]
