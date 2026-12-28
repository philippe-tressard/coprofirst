"""Le lot qu'un aidant tient de la personne aidée vaut ce que vaut la délégation (`lots_delegues`).

Il s'éteint avec elle — geste, date, compte supprimé — et avec le lien de la personne aidée. Il
demeure dès que quelque chose rattache l'aidant pour lui-même.
"""

from __future__ import annotations

import json
from datetime import timedelta

import pytest
from fastapi import BackgroundTasks
from sqlmodel import Session, select

from app.models.core import (
    LotImport,
    RoleUtilisateur,
    StatutLotImport,
    StatutUtilisateur,
    TypeLien,
    UserLot,
)
from app.models.delegations import Delegation
from app.utils import horloge
from app.utils.aide_du_compte import rattacher_l_aide
from app.utils.conservation_donnees import purger
from app.utils.correction_import_lot import lier_les_occupants
from app.utils.lots_delegues import eteindre
from app.utils.rattachement_locataire import delier_locataire
from app.utils.resolution_lots import resoudre_imports
from app.utils.revocation_delegation import revoquer
from app.utils.suppression_compte import supprimer_compte
from app.utils.vente_annulation import annuler
from tests.aides_base import session_fk_fixture  # noqa: F401 — la fixture
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import conseil, lot_neuf, rattacher_au_lot
from tests.aides_vente import compte_de, vendre


@pytest.fixture()
def cas(session_fk):
    """La personne aidée, son lot, et l'aidant que la validation vient de rattacher."""
    session = session_fk
    aidee = compte_de(session, "Durand", prenom="Hélène")
    aidant = compte_de(
        session,
        "Perrin",
        StatutUtilisateur.aidant,
        roles="résident",
        nom_aide="DURAND",
        prenom_aide="Helene",
    )
    lot = lot_neuf(session, "12")
    rattacher_au_lot(session, aidee, lot, TypeLien.propriétaire)
    rattacher_l_aide(session, aidant, conseil(session).id, BackgroundTasks())
    session.commit()
    return session, aidee, aidant, lot


def _lien(session, compte) -> UserLot | None:
    return session.exec(select(UserLot).where(UserLot.user_id == compte.id)).first()


def _delegation(session) -> Delegation:
    return session.exec(select(Delegation)).one()


def _revoquer(session, aidee) -> None:
    revoquer(session, _delegation(session), aidee.id, horloge.maintenant())
    session.commit()


def _expirer(session, _aidee) -> None:
    delegation, jour = _delegation(session), horloge.aujourd_hui()
    delegation.date_fin = jour - timedelta(days=1)
    session.add(delegation)
    session.commit()
    purger(session, horloge.maintenant(), jour)


@pytest.fixture(params=[_revoquer, _expirer], ids=["revoquee", "expiree"])
def finir(request):
    """Les deux fins d'une délégation."""
    return request.param


def test_la_copie_nomme_sa_delegation_et_s_eteint_avec_elle(cas):
    session, aidee, aidant, _ = cas
    assert _lien(session, aidant).delegation_id == _delegation(session).id
    assert _lien(session, aidee).delegation_id is None
    assert eteindre(session) == 0, "tant qu'elle tient, rien ne s'éteint"
    _revoquer(session, aidee)
    assert _lien(session, aidant) is None
    assert _lien(session, aidee).actif


@pytest.mark.parametrize(("fin", "reste"), [(0, True), (-1, False)], ids=["aujourd'hui", "hier"])
def test_la_date_passee_l_eteint_au_passage_du_jour(cas, fin, reste):
    session, _, aidant, _ = cas
    jour = horloge.aujourd_hui()
    delegation = _delegation(session)
    delegation.date_fin = jour + timedelta(days=fin)
    session.add(delegation)
    session.commit()
    purger(session, horloge.maintenant(), jour)
    assert (_lien(session, aidant) is not None) is reste


def test_elle_s_eteint_avec_le_lien_de_la_personne_aidee(cas):
    session, aidee, aidant, _ = cas
    lien = _lien(session, aidee)
    lien.actif = False
    session.add(lien)
    session.commit()
    assert eteindre(session) == 1 and _lien(session, aidant) is None


def test_elle_s_eteint_quand_la_personne_aidee_n_est_plus_locataire(cas):
    session, aidee, aidant, lot = cas
    lien = _lien(session, aidee)
    lien.type_lien = TypeLien.locataire
    session.add(lien)
    session.commit()
    delier_locataire(session, aidee.id, lot.id)
    session.commit()
    assert _lien(session, aidant) is None


def test_elle_s_eteint_quand_le_fichier_nomme_un_autre(cas):
    session, aidee, aidant, lot = cas
    session.add(
        LotImport(
            numero="12",
            type_raw="AP",
            nom_coproprietaire="MARTIN Paul",
            lot_id=lot.id,
            statut=StatutLotImport.utilisateur_lie,
            utilisateurs_json=json.dumps([{"user_id": aidee.id, "type_lien": "propriétaire"}]),
        )
    )
    session.commit()
    resoudre_imports(session)
    session.commit()
    assert _lien(session, aidee) is None and _lien(session, aidant) is None


def test_le_compte_de_la_personne_aidee_supprime(cas):
    session, aidee, aidant, _ = cas
    supprimer_compte(session, aidee.id)
    session.commit()
    assert _lien(session, aidant) is None


def test_le_conseil_retire_le_lot_a_la_personne_aidee(moteur):
    http, acteur = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        aidee = compte_de(s, "Durand", prenom="Hélène")
        aidant = compte_de(
            s, "Perrin", StatutUtilisateur.aidant, nom_aide="Durand", prenom_aide="Hélène"
        )
        rattacher_au_lot(s, aidee, lot_neuf(s, "12"), TypeLien.propriétaire)
        rattacher_l_aide(s, aidant, acteur, BackgroundTasks())
        s.commit()
        lien = _lien(s, aidee).id
    assert http.delete(f"/admin/user-lots/{lien}").status_code == 200
    with Session(moteur) as s:
        assert s.exec(select(UserLot)).all() == []


def test_l_aidant_que_le_conseil_rattache_garde_le_lot(cas, finir):
    session, aidee, aidant, lot = cas
    occupant = {"user_id": aidant.id, "type_lien": "propriétaire"}
    #  Son lien est là, éteint ou non : c'est le geste du conseil qui en fait le sien.
    lien = _lien(session, aidant)
    lien.actif = False
    session.add(lien)
    session.commit()
    lier_les_occupants(session, [occupant], lot.id, choisis=True)
    finir(session, aidee)
    assert _lien(session, aidant).actif and _lien(session, aidant).delegation_id is None


def test_l_aidant_que_le_fichier_du_lot_nomme_garde_le_lot(cas, finir):
    session, aidee, aidant, lot = cas
    session.add(
        LotImport(
            numero="12",
            type_raw="APPARTEMENT",
            no_coproprietaire="1",
            nom_coproprietaire="PERRIN Paul",
            lot_id=lot.id,
            statut=StatutLotImport.resolu,
            utilisateurs_json=json.dumps([{"user_id": aidant.id, "type_lien": "propriétaire"}]),
        )
    )
    session.commit()
    finir(session, aidee)
    lien = _lien(session, aidant)
    assert lien.actif and lien.delegation_id is None


def test_un_lien_d_avant_ne_bouge_pas(cas, finir):
    """Rien ne dit d'où il vient : le site ne devine pas."""
    session, aidee, aidant, _ = cas
    lien = _lien(session, aidant)
    lien.delegation_id = None
    session.add(lien)
    session.commit()
    finir(session, aidee)
    assert _lien(session, aidant).actif


def test_l_aidant_achete_puis_la_vente_s_annule(cas):
    session, aidee, aidant, lot = cas
    delegation = _delegation(session).id
    #  Son profil corrigé d'abord : la vente l'exige d'un acheteur.
    aidant.statut = StatutUtilisateur.copropriétaire_résident
    session.add(aidant)
    session.commit()
    vente = vendre(session, [lot], [aidee], [aidant], devenir={aidee.id: "part"})
    lien = _lien(session, aidant)
    assert lien.actif and lien.delegation_id is None, "ce lot est désormais le sien"
    annuler(session, vente, conseil(session))
    session.commit()
    session.refresh(lien)
    assert lien.actif and lien.delegation_id == delegation
