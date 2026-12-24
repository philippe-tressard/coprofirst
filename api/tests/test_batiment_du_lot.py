"""Un lot se situe pareil dans « Mes lots », les fiches, l'administration et le bail (#4022).

Un parking n'est d'aucun bâtiment dans l'acte, mais un ascenseur le dessert : le plan le montrait
au bâtiment 4 pendant que les listes et les fiches se taisaient. `utils/batiment_du_lot` le dit
pour tous ; `batiment_nom` et `batiment_id` restent ceux de l'acte.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from sqlmodel import Session

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import Batiment, Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur, TypeLien, UserLot
from app.utils.batiment_du_lot import ids_situants, situation_du_lot, situations
from tests.aides_fiches_cs import lignes_recherche
from tests.aides_http import client_http
from tests.aides_plan_niveaux import (  # noqa: F401 — les fixtures `scene` et `desservie`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_desservie,
    fixture_scene_du_plan,
    rect,
    zone_saisie,
)
from tests.aides_requetes import compteur

APP = Path(__file__).resolve().parents[1] / "app"


def _rattacher(base, *lots) -> tuple:
    http, ident = client_http(base, RoleUtilisateur.propriétaire)
    with Session(base) as s:
        for lot in lots:
            s.add(UserLot(user_id=ident, lot_id=lot, type_lien=TypeLien.propriétaire, actif=True))
        s.commit()
    return http, ident


def test_la_desserte_situe_un_lot_que_l_acte_ne_range_nulle_part(desservie):
    base, _, conseil, _, ids = desservie
    mien, _ = _rattacher(base, ids["p2"])
    administration = {lot["id"]: lot for lot in conseil.get("/lots/admin/tous").json()}
    vues = {
        "administration": administration[ids["p2"]],
        "mes lots": mien.get("/lots/mes-lots").json()[0],
        "étage corrigé": mien.patch(f"/lots/{ids['p2']}/etage", json={"etage": -1}).json(),
        "fiche du lot": conseil.get(f"/admin/fiches/lots/{ids['p2']}").json()["lot"],
    }
    for vue, lot in vues.items():
        assert lot["batiment_situation"] == "Bât. 2", vue
        #  Ce que l'acte dit ne bouge pas : les droits et les apps publiées le lisent.
        assert (lot["batiment_id"], lot["batiment_nom"]) == (None, None), vue
    logement = administration[ids["l1"]]
    assert logement["batiment_situation"] == logement["batiment_nom"] == "Bât. 1"


def test_l_acte_passe_avant_la_desserte_et_un_lot_sans_les_deux_n_est_nulle_part(desservie):
    base, *_, ids = desservie
    with Session(base) as s:
        lot = s.get(Lot, ids["l1"])
        lot.circulation_perimetre_id = ids["asc2"]
        perdu = Lot(numero="999", type=TypeLot.cave, nature=NatureLot.cave, etage=-1)
        s.add_all([lot, perdu])
        s.commit()
        assert ids_situants([lot, perdu]) == {lot.id: ids["bat1"]}
        assert situations(s, [perdu]) == {} and situation_du_lot(s, perdu) is None
        assert situation_du_lot(s, None) is None


def test_la_recherche_situe_et_filtre_par_le_batiment_affiche(desservie):
    """Un parking écrit « Bât. 2 » se trouve sous le filtre « Bât. 2 »."""
    _, admin, conseil, _, ids = desservie
    #  Dessinée avec une porte, la place est un box.
    n = creer_niveau(admin, batiment_id=None, etage=-1)
    ferme = zone_saisie("lot", 0, 0, 3, 5, ids["p1"], portes=[[0, 2]])
    enregistrer_niveau(admin, n, [ferme], contours=[rect(-20, 0, 20, 8)])
    au_2 = lignes_recherche(conseil, objet="lots", batiment=ids["bat2"])
    assert [(x["id"], x["sous_titre"]) for x in au_2] == [(ids["p2"], "Bât. 2 · SS 1")]
    #  Un box se cherche sous son nom, et plus parmi les parkings.
    for nature, attendu in (("box", "p1"), ("parking", "p2")):
        trouves = lignes_recherche(conseil, objet="lots", nature=nature)
        assert [x["id"] for x in trouves] == [ids[attendu]], nature
    lot = conseil.get(f"/admin/fiches/lots/{ids['p1']}").json()["lot"]
    assert lot["libelle_nature"] == lot["libelle_type_complet"] == "Box"
    assert (lot["nature"], lot["type"], lot["nom_du_lot"]) == (
        "parking",
        "parking",
        "Box (lot\u00a0951)",
    )


def test_le_bail_situe_le_lot_loue(desservie):
    base, *_, ids = desservie
    _, bailleur = _rattacher(base, ids["p2"])
    http, locataire = client_http(base, RoleUtilisateur.résident)
    with Session(base) as s:
        s.add(
            LocationBail(
                lot_id=ids["p2"],
                bailleur_id=bailleur,
                locataire_id=locataire,
                date_entree=date(2026, 1, 1),
                statut=StatutBail.actif,
            )
        )
        s.commit()
    (bail,) = http.get("/bailleur/mes-locations").json()
    assert (bail["lot_batiment_situation"], bail["lot_batiment_nom"]) == ("Bât. 2", None)
    assert bail["lot_etage_libelle_complet"] == "SS 1"


def test_une_liste_lit_les_batiments_une_seule_fois(desservie):
    base, *_, ids = desservie
    with Session(base) as s:
        lots = [s.get(Lot, ids[cle]) for cle in ("l1", "l2", "l3", "p1", "p2")]
        with compteur(base) as vues:
            assert len(situations(s, lots)) == 5
        assert len(vues) == 1, vues
        assert {s.get(Batiment, b).numero for b in ids_situants(lots).values()} == {"1", "2"}


def test_aucune_lecture_ne_montre_le_batiment_de_l_acte_d_un_lot():
    """🔒 Afficher `lot.batiment_nom`, c'est taire le bâtiment des parkings : un écran de plus
    divergerait. Le pendant du site : `npm run lint:nom-lot`."""
    motif = re.compile(r"\blot\.batiment_nom\b")
    assert motif.search("_e(lot.batiment_nom)")
    fautifs = [
        str(f.relative_to(APP))
        for f in APP.rglob("*.py")
        if motif.search(f.read_text(encoding="utf-8"))
    ]
    assert fautifs == []
