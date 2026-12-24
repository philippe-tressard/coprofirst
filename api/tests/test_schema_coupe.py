"""Le schéma en coupe range chaque lot, et n'en perd aucun (#3855).

Au-dessus du sol : un schéma par bâtiment, du plus haut étage au rez-de-chaussée. Sous le
sol : un schéma par niveau, les lots groupés par la circulation qui les dessert. Un lot
sans étage, ou sans bâtiment au-dessus du sol, va aux « non situés » : un lot qui
disparaîtrait du schéma passerait pour inexistant. La réponse ne porte ni personne ni
tantième, et seuls le conseil et l'administration la lisent.

Les lots sont inventés, comme toute donnée du dépôt (public).
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.database import engine
from app.models.copropriete import Batiment, Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur
from app.utils.etages import etage_label
from app.utils.perimetres import arbre
from app.utils.schema_coupe import schema_en_coupe
from tests.aides_http import base_http, client_http


def _lot(numero, nature, etage, batiment_id=None, porte=None, circulation=None) -> Lot:
    return Lot(
        numero=numero,
        type=TypeLot.parking if nature is NatureLot.parking else TypeLot.appartement,
        nature=nature,
        etage=etage,
        batiment_id=batiment_id,
        numero_usage=porte,
        circulation_perimetre_id=circulation,
    )


def _numeros(cases, poses) -> list[str]:
    return [c.numero for c in cases if c.id in poses]


def test_chaque_lot_trouve_sa_place(batiments):
    """Bâtiment et étage (même inconnu), niveau et circulation, ou « non situés »."""
    ascenseurs = sorted(
        (n for n in arbre().values() if n.code.lower().endswith("ascenseur")),
        key=lambda n: n.code,
    )
    assert len(ascenseurs) >= 2, "l'arbre semé a un ascenseur par bâtiment"
    un, deux = ascenseurs[0], ascenseurs[1]
    b1, b2 = batiments[0], batiments[1]
    poses = [
        _lot("901", NatureLot.logement, 2, b1, porte="12"),
        _lot("902", NatureLot.logement, 2, b1, porte="3"),
        _lot("903", NatureLot.logement, 0, b1),
        _lot("904", NatureLot.logement, 1, b2, porte="5"),
        _lot("905", NatureLot.parking, -2, porte="10", circulation=deux.id),
        _lot("906", NatureLot.parking, -2, porte="9", circulation=deux.id),
        _lot("907", NatureLot.parking, -2, porte="4", circulation=un.id),
        _lot("908", NatureLot.parking, -2, porte="1"),
        _lot("909", NatureLot.cave, -1, circulation=un.id),
        _lot("910", NatureLot.logement, None, b2),
        _lot("911", NatureLot.commerce, 0),
        _lot("912", NatureLot.cave, None),
    ]
    with Session(engine) as s:
        s.add_all(poses)
        s.commit()
        ids = {lot.id for lot in poses}
        try:
            schema = schema_en_coupe(s)
        finally:
            for lot in s.exec(select(Lot).where(Lot.id.in_(ids))).all():  # type: ignore[union-attr]
                s.delete(lot)
            s.commit()

    par_bat = {b.id: b for b in schema.batiments}
    premier = par_bat[b1]
    assert premier.libelle == "Bât. 1"
    #  Du plus haut au rez-de-chaussée, et les portes dans l'ordre des nombres (3 avant 12).
    assert [n.etage for n in premier.niveaux] == [2, 0]
    assert premier.niveaux[0].libelle == "2ème étage"
    assert _numeros(premier.niveaux[0].lots, ids) == ["902", "901"]
    assert _numeros(par_bat[b2].niveaux[0].lots, ids) == ["904"]
    #  Un lot de bâtiment connu sans étage reste dans son bâtiment, en dernière rangée.
    sans_etage = par_bat[b2].niveaux[-1]
    assert (sans_etage.etage, sans_etage.libelle) == (None, "")
    assert _numeros(sans_etage.lots, ids) == ["910"]
    #  Les bâtiments dans l'ordre de leur numéro.
    assert [b.id for b in schema.batiments][:2] == [b1, b2]

    sous_sols = {n.etage: n for n in schema.sous_sols}
    assert [n.etage for n in schema.sous_sols] == [-1, -2]
    groupes = {g.code: g for g in sous_sols[-2].circulations}
    assert _numeros(groupes[deux.code].lots, ids) == ["906", "905"]
    assert _numeros(groupes[un.code].lots, ids) == ["907"]
    #  Le libellé de l'arbre, jamais le code brut.
    assert groupes[un.code].libelle and groupes[un.code].libelle != un.code
    #  Sans circulation connue : un groupe à part, en dernier, sans code ni libellé.
    assert sous_sols[-2].circulations[-1].code is None
    assert _numeros(sous_sols[-2].circulations[-1].lots, ids) == ["908"]
    assert _numeros(sous_sols[-1].circulations[0].lots, ids) == ["909"]

    #  Sans bâtiment, hors sous-sol : non situé, qu'il ait un étage ou non.
    assert _numeros(schema.non_situes, ids) == ["911", "912"]
    #  Aucun lot perdu, aucun lot compté deux fois.
    vus = [c.id for b in schema.batiments for n in b.niveaux for c in n.lots]
    vus += [c.id for n in schema.sous_sols for g in n.circulations for c in g.lots]
    vus += [c.id for c in schema.non_situes]
    assert sorted(i for i in vus if i in ids) == sorted(ids)


def test_une_case_nomme_le_lot_sans_personne():
    """La case porte de quoi nommer et retrouver le lot : rien d'une personne ni d'une charge.

    Ses photos, au sous-sol, ne se lisent qu'au conseil (`test_plan_photos`).
    """
    from app.utils.schema_coupe import CaseLot

    assert set(CaseLot.model_fields) == {
        "id",
        "numero",
        "numero_usage",
        "nom_courant",
        "nature",
        "libelle_nature",
        "nom_du_lot",
        #  Réservées au conseil (#3856) : ouvrir le schéma demandera de les en retirer.
        "photos",
    }


def test_le_schema_se_dit_dans_la_langue_du_lecteur(batiments):
    with Session(engine) as s:
        lot = _lot("921", NatureLot.parking, -1, porte="7")
        s.add(lot)
        s.commit()
        try:
            schema = schema_en_coupe(s, "en")
        finally:
            s.delete(s.get(Lot, lot.id))
            s.commit()
    niveau = schema.sous_sols[0]
    case = next(c for g in niveau.circulations for c in g.lots if c.numero == "921")
    assert case.nom_du_lot == "Parking space 7 (unit\u00a0921)"
    assert niveau.libelle == etage_label(-1, suffixe=True, langue="en")


def test_seuls_le_conseil_et_l_administration_le_lisent():
    with base_http() as moteur:
        with Session(moteur) as s:
            s.add(Batiment(copropriete_id=1, numero="1"))
            s.commit()
        for role, attendu in (
            (RoleUtilisateur.résident, 403),
            (RoleUtilisateur.propriétaire, 403),
            (RoleUtilisateur.externe, 403),
            (RoleUtilisateur.conseil_syndical, 200),
            (RoleUtilisateur.admin, 200),
        ):
            http, _ = client_http(moteur, role)
            assert http.get("/lots/schema-coupe").status_code == attendu, role
        anonyme, _ = client_http(moteur, None)
        assert anonyme.get("/lots/schema-coupe").status_code == 401
