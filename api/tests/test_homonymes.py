"""Un nom que portent deux foyers ne désigne personne : le conseil arbitre (27/12/2026, #4232).

Un foyer — le même nom ET un lot en commun — n'est pas une homonymie. Ce qui est déjà attribué ne
bouge pas.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import StatutUtilisateur, Telecommande, TypeLien
from app.models.core import Utilisateur
from app.utils.auto_match_service import auto_match_pour_utilisateur
from app.utils.homonymes import a_un_homonyme, porteurs_du_nom
from app.utils.porteurs_acces import acces_de
from app.utils.resolution_lots import rapprocher_imports, resoudre_imports
from app.utils.types_acces import TELECOMMANDE
from tests.aides_base import compte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_lots_du_nom import cs  # noqa: F401 — la fixture `cs`
from tests.aides_lots_du_nom import ligne_du_fichier, lots_du_compte, valider_le_compte
from tests.aides_location import lot_neuf, rattacher_au_lot

RESIDENT = StatutUtilisateur.copropriétaire_résident


def _anne(s: Session, prefixe: str, nom="Durand", prenom="Anne", **champs) -> Utilisateur:
    return compte(s, prefixe=prefixe, nom=nom, prenom=prenom, statut=RESIDENT, **champs)


@pytest.mark.parametrize(
    ("autre", "partage", "ambigu"),
    [
        ({}, False, True),
        ({"nom": "DÛRAND", "prenom": "anne"}, False, True),
        ({}, True, False),
        ({"prenom": "Paul"}, False, False),
        ({"actif": False}, False, False),
    ],
    ids=["deux foyers", "accent et casse", "un foyer", "autre prénom", "compte fermé"],
)
def test_ce_qu_est_une_homonymie(moteur, autre, partage, ambigu):
    with Session(moteur) as s:
        anne, seconde = _anne(s, "anne"), _anne(s, "seconde", **autre)
        rattacher_au_lot(s, anne, lot_neuf(s, "1"), TypeLien.propriétaire)
        commun = lot_neuf(s, "2")
        rattacher_au_lot(s, seconde, commun, TypeLien.propriétaire)
        if partage:
            rattacher_au_lot(s, anne, commun, TypeLien.propriétaire)
        s.flush()
        assert a_un_homonyme(s, anne) is ambigu


def test_le_nom_de_famille_seul_rend_tout_le_monde(moteur):
    with Session(moteur) as s:
        anne, paul = _anne(s, "anne"), _anne(s, "paul", prenom="Paul")
        _anne(s, "luc", nom="Martin")
        assert {c.id for c in porteurs_du_nom(s, "durand")} == {anne.id, paul.id}
        assert porteurs_du_nom(s, "") == []


def test_a_la_validation_rien_ne_se_rattache_seul_et_le_conseil_lit_pourquoi(moteur, cs):  # noqa: F811
    with Session(moteur) as s:
        premiere = _anne(s, "premiere")
        lot = lot_neuf(s, "12")
        rattacher_au_lot(s, premiere, lot, TypeLien.propriétaire)
        ligne = ligne_du_fichier(s, "1", "DURAND Anne", avec_lot=True)
        neuve = _anne(s, "neuve", actif=False).id
        s.commit()
        premiere_id = premiere.id

    lu = cs.get(f"/admin/utilisateurs/{neuve}/lots-du-nom").json()
    assert [x["import_id"] for x in lu["lignes"]] == [ligne]
    (porteur,) = lu["porteurs"]
    assert porteur["identique"] is True and "12" in porteur["lots"][0]

    rendu = valider_le_compte(cs, neuve)
    assert lots_du_compte(moteur, neuve) == {}
    assert rendu["annonce"]["ton"] == "warning"

    r = cs.post(f"/admin/utilisateurs/{neuve}/lots-du-nom/confirmer", json={"import_ids": [ligne]})
    assert r.status_code == 200, r.text
    assert lots_du_compte(moteur, neuve) == {"1": "propriétaire"}
    assert lots_du_compte(moteur, premiere_id) == {"12": "propriétaire"}


def test_a_l_import_la_ligne_attend_et_le_lien_pose_reste(moteur):
    with Session(moteur) as s:
        premiere, seconde = _anne(s, "premiere"), _anne(s, "seconde")
        rattacher_au_lot(s, premiere, lot_neuf(s, "12"), TypeLien.propriétaire)
        for numero in ("12", "13"):
            ligne_du_fichier(s, numero, "DURAND Anne")
        rapprocher_imports(s)
        s.flush()
        resoudre_imports(s)
        s.commit()
        ids = premiere.id, seconde.id
    assert [lots_du_compte(moteur, i) for i in ids] == [{"12": "propriétaire"}, {}]


def test_le_conjoint_que_le_conseil_rattache_retrouve_les_badges_du_lot(moteur, cs):  # noqa: F811
    """Le fichier ne nomme que Paul, et le badge est déjà au lot."""
    with Session(moteur) as s:
        paul = _anne(s, "paul", prenom="Paul")
        ligne = ligne_du_fichier(s, "1", "DURAND Paul", avec_lot=True)
        auto_match_pour_utilisateur(paul, s)
        (lot_id,) = [x.lot_id for x in s.get(Utilisateur, paul.id).user_lots]
        s.add(Telecommande(code="TC-1", lot_id=lot_id, chez_locataire=False))
        anne = _anne(s, "anne", actif=False).id
        s.commit()
    valider_le_compte(cs, anne, import_ids=[ligne])
    assert lots_du_compte(moteur, anne) == {"1": "propriétaire"}
    with Session(moteur) as s:
        assert [a.code for a in acces_de(s, TELECOMMANDE, anne)] == ["TC-1"]
