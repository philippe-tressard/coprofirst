"""Les libellés d'un lot se servent dans la langue du lecteur (#3392).

`LotRead` porte le type, la nature, le nom du lot et l'étage en clair (#2507, #2633) :
le site et les apps les affichent tels quels. Ils étaient calculés sans langue — un
lecteur anglais lisait « Appartement – T3 », « Logement 15 », « 2ème étage ». La langue
est celle de la requête (`langue_de_la_requete`) ; en français, rien ne change.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur, TypeLien, UserLot
from app.utils.libelles_lot import libelle_type_complet, libelle_type_lot, nom_du_lot
from tests.aides_http import base_http, client_http


def _poser(moteur, ident: int) -> None:
    from sqlmodel import Session

    with Session(moteur) as s:
        lot = Lot(
            numero="15",
            type=TypeLot.appartement,
            nature=NatureLot.logement,
            type_appartement="T3",
            etage=2,
        )
        s.add(lot)
        s.flush()
        s.add(UserLot(user_id=ident, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=True))
        s.commit()


def _mes_lots(langue: str) -> dict:
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident, langue=langue)
        _poser(moteur, ident)
        return http.get("/lots/mes-lots").json()[0]


def test_mes_lots_en_francais_ne_changent_pas():
    lu = _mes_lots("fr")
    assert (lu["libelle_type_complet"], lu["libelle_nature"], lu["nom_du_lot"]) == (
        "Appartement – T3",
        "Logement",
        "Logement 15",
    )
    assert (lu["etage_libelle"], lu["etage_libelle_complet"]) == ("2ème", "2ème étage")


def test_mes_lots_en_anglais():
    lu = _mes_lots("en")
    assert (lu["libelle_type"], lu["libelle_type_complet"]) == ("Flat", "Flat – T3")
    assert (lu["libelle_nature"], lu["nom_du_lot"]) == ("Dwelling", "Dwelling 15")
    assert lu["etage_libelle_complet"] == "2nd floor"


def test_le_tableau_des_charges_nomme_les_lots_dans_la_langue():
    """`/lots/mes-charges` recalcule le nom du lot : il suit la même langue."""
    from app.utils.lecture_lots import QuotePart
    from app.utils.tableau_charges import tableau_des_charges

    part = QuotePart(cle="gen", libelle="Générales", numerateur=218, denominateur=1000)
    lot = SimpleNamespace(id=1, numero="450", nature="parking", type="parking", quotes_parts=[part])
    assert tableau_des_charges([lot]).colonnes[0].nom == "Place 450"
    assert tableau_des_charges([lot], "en").colonnes[0].nom == "Space 450"


def test_chaque_nature_et_chaque_nom_se_disent_en_anglais():
    """Aucune nature ne retombe sur son code mis en forme en anglais."""
    for nature in NatureLot:
        assert libelle_type_lot(nature, "en") != libelle_type_lot(nature), nature
    place = SimpleNamespace(numero="450", nature="parking", type="parking")
    assert nom_du_lot(place) == "Place 450"
    assert nom_du_lot(place, "en") == "Space 450"
    assert libelle_type_complet("appartement", "T2", "en") == "Flat – T2"
