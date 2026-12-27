"""Un bail en cours suit le lien de son bailleur au lot : le lien retiré, le bail reste au lot.

Ce qui est tenu, par les routes de l'administration :

- le lien d'un copropriétaire retiré, ses baux EN COURS sur ce lot n'ont plus de bailleur, et
  reviennent au seul copropriétaire inscrit s'il y en a un ; un bail terminé garde le sien ;
- ses baux d'un autre lot, et ceux d'un autre bailleur du même lot, ne changent pas ;
- un lien défait puis refait, un titre changé entre copropriétaire et bailleur, ne coûtent
  rien : même à deux copropriétaires, où personne ne reprendrait le bail à leur place ;
- le geste s'écrit dans l'historique du bail, avec son auteur ;
- le locataire garde son bail, son lot et ses badges : seul le nom du bailleur le quitte.
"""

from __future__ import annotations

import json
from datetime import date

import pytest
from sqlmodel import Session, select

from app.models.bailleur import GesteBail
from app.models.core import (
    LocationBail,
    LotImport,
    RoleUtilisateur,
    StatutBail,
    StatutLotImport,
    TypeLien,
    UserLot,
)
from app.utils.resolution_lots import resoudre_imports
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import lot_neuf, rattacher_au_lot, vigik_du_lot


@pytest.fixture()
def cs(moteur):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)


@pytest.fixture()
def alice(moteur):
    """Un copropriétaire connecté, et son identifiant."""
    return client_http(moteur, RoleUtilisateur.propriétaire)


def _lien(s: Session, user_id: int, lot, nature=TypeLien.propriétaire) -> int:
    from app.models.core import Utilisateur

    rattacher_au_lot(s, s.get(Utilisateur, user_id), lot, nature)
    return s.exec(
        select(UserLot.id).where(UserLot.user_id == user_id, UserLot.lot_id == lot.id)
    ).one()


def _bail(s: Session, bailleur_id: int | None, lot, **champs) -> int:
    bail = LocationBail(
        lot_id=lot.id, bailleur_id=bailleur_id, date_entree=date(2026, 9, 1), **champs
    )
    s.add(bail)
    s.commit()
    return bail.id


def _bailleurs(moteur, *baux: int) -> list[int | None]:
    with Session(moteur) as s:
        return [s.get(LocationBail, b).bailleur_id for b in baux]


def test_le_lien_retire_ses_baux_en_cours_n_ont_plus_de_bailleur(moteur, cs, alice):
    conseil, cs_id = cs
    http, ident = alice
    with Session(moteur) as s:
        lot, autre_lot = lot_neuf(s, "12"), lot_neuf(s, "14")
        lien = _lien(s, ident, lot)
        _lien(s, ident, autre_lot)
        en_cours = _bail(s, ident, lot)
        termine = _bail(s, ident, lot, statut=StatutBail.termine)
        ailleurs = _bail(s, ident, autre_lot)
    assert http.get(f"/bailleur/baux/{en_cours}").status_code == 200, "le témoin"

    assert conseil.delete(f"/admin/user-lots/{lien}").status_code == 200

    assert _bailleurs(moteur, en_cours, termine, ailleurs) == [None, ident, ident]
    assert http.get(f"/bailleur/baux/{en_cours}").status_code == 403
    assert http.patch(f"/bailleur/baux/{en_cours}", json={"notes": "x"}).status_code == 403
    vus = {b["id"]: b["bailleur_id"] for b in conseil.get("/bailleur/baux-du-conseil").json()}
    assert vus[en_cours] is None, "le conseil le voit, sans bailleur"
    with Session(moteur) as s:
        (geste,) = s.exec(select(GesteBail).where(GesteBail.bail_id == en_cours)).all()
        assert (geste.geste, geste.acteur_id) == ("bailleur_retire", cs_id)


def test_le_seul_coproprietaire_inscrit_reprend_le_bail(moteur, cs, alice):
    _, ident = alice
    with Session(moteur) as s:
        lot = lot_neuf(s, "12")
        lien = _lien(s, ident, lot)
        bob = compte(s, prefixe="bob").id
        _lien(s, bob, lot, TypeLien.bailleur)
        d_alice, de_bob = _bail(s, ident, lot), _bail(s, bob, lot)
    assert cs[0].delete(f"/admin/user-lots/{lien}").status_code == 200
    assert _bailleurs(moteur, d_alice, de_bob) == [bob, bob]


def test_retirer_un_locataire_ne_change_pas_le_bailleur(moteur, cs, alice):
    _, ident = alice
    with Session(moteur) as s:
        lot = lot_neuf(s, "12")
        _lien(s, ident, lot)
        lien = _lien(s, compte(s, prefixe="loc").id, lot, TypeLien.locataire)
        bail = _bail(s, ident, lot)
    assert cs[0].delete(f"/admin/user-lots/{lien}").status_code == 200
    assert _bailleurs(moteur, bail) == [ident]


CE_QUE_LIT_LE_LOCATAIRE = (
    "/lots/mes-lots",
    "/lots/mes-perimetres",
    "/acces/mes-vigiks",
    "/bailleur/mes-acces-recus",
    "/bailleur/mon-bail",
    "/bailleur/mes-locations",
)


def _sans_le_bailleur(corps):
    if isinstance(corps, list):
        return [_sans_le_bailleur(c) for c in corps]
    if isinstance(corps, dict):
        return {c: _sans_le_bailleur(v) for c, v in corps.items() if not c.startswith("bailleur_")}
    return corps


@pytest.mark.parametrize("coproprietaires_restants", [0, 1, 2])
def test_le_locataire_garde_ses_acces(moteur, cs, alice, coproprietaires_restants):
    _, ident = alice
    locataire, loc_id = client_http(moteur, RoleUtilisateur.résident)
    with Session(moteur) as s:
        lot = lot_neuf(s, "12")
        lien = _lien(s, ident, lot)
        for i in range(coproprietaires_restants):
            _lien(s, compte(s, prefixe=f"copro{i}").id, lot)
        _lien(s, loc_id, lot, TypeLien.locataire)
        bail = _bail(s, ident, lot, locataire_id=loc_id)
        vigik_du_lot(s, lot, "V-12", bail_id=bail, chez_locataire=True)

    def lu():
        reponses = {a: locataire.get(a) for a in CE_QUE_LIT_LE_LOCATAIRE}
        assert {r.status_code for r in reponses.values()} == {200}
        return {a: _sans_le_bailleur(r.json()) for a, r in reponses.items()}

    avant = lu()
    assert all(avant.values()), "le témoin : chaque écran montre quelque chose"
    assert cs[0].delete(f"/admin/user-lots/{lien}").status_code == 200
    assert lu() == avant


def _ligne(s: Session, lot, *occupants: tuple[int, str], **champs) -> int:
    ligne = LotImport(
        numero=lot.numero,
        type_raw="AP",
        lot_id=lot.id,
        utilisateurs_json=json.dumps([{"user_id": i, "type_lien": t} for i, t in occupants]),
        **{"statut": StatutLotImport.resolu} | champs,
    )
    s.add(ligne)
    s.commit()
    return ligne.id


@pytest.mark.parametrize(
    ("titre", "garde"), [("bailleur", True), ("locataire", False), (None, False)]
)
def test_corriger_la_ligne_d_import_suit_la_meme_regle(moteur, cs, alice, titre, garde):
    """Deux copropriétaires : un bail perdu par erreur ne serait repris par personne."""
    _, ident = alice
    with Session(moteur) as s:
        lot = lot_neuf(s, "12")
        bob, carl = compte(s, prefixe="bob").id, compte(s, prefixe="carl").id
        for uid in (ident, bob, carl):
            _lien(s, uid, lot)
        ligne = _ligne(s, lot, *((i, "propriétaire") for i in (ident, bob, carl)))
        bail = _bail(s, ident, lot)
    occupants = [{"user_id": i, "type_lien": "propriétaire"} for i in (bob, carl)]
    if titre:
        occupants.append({"user_id": ident, "type_lien": titre})
    r = cs[0].patch(f"/lots/admin/imports/{ligne}", json={"utilisateurs": occupants})
    assert r.status_code == 200, r.text
    assert _bailleurs(moteur, bail) == [ident if garde else None]


def test_la_resolution_en_masse_suit_la_meme_regle(moteur, alice):
    """Le nom de la ligne n'est plus celui du compte : le lien part, et le bail avec lui."""
    _, ident = alice
    with Session(moteur) as s:
        lot = lot_neuf(s, "12")
        _lien(s, ident, lot)
        _ligne(
            s,
            lot,
            (ident, "propriétaire"),
            statut=StatutLotImport.lot_lie,
            nom_coproprietaire="DURANDAL Zoé",
        )
        bail = _bail(s, ident, lot)
        resoudre_imports(s)
        s.commit()
        assert s.exec(select(UserLot).where(UserLot.user_id == ident)).all() == []
    assert _bailleurs(moteur, bail) == [None]
