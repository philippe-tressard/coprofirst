"""La fiche d'une personne SANS compte (#3972) : le copropriétaire que seul le fichier des lots
nomme, le locataire que seul un bail décrit.

1. la recherche y mène, et la fiche réunit TOUS ses lots, ses baux et ses badges ;
2. la fiche d'un lot dit ses autres lots, et « Copropriétaire » — le fichier ne sait pas s'il
   y habite ;
3. sa référence ne porte jamais son nom, et cesse de répondre quand il s'inscrit ;
4. ce que la recherche compte « à vérifier » est ce que la fiche liste ;
5. le PDF échappe et nomme ses sources.
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session

from app.models.bailleur import StatutBail
from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import LocationBail, RoleUtilisateur, TypeLien, UserLot
from app.routers.admin.fiches_pdf import html_fiche_sans_compte
from app.routers.admin.fiches_schemas import FicheSansCompte
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_badges import _badge, _copro_du_fichier
from tests.aides_base import compte
from tests.aides_fiches_cs import lignes_recherche
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)


@pytest.fixture(name="ids")
def _ids(moteur) -> dict:
    """Odile, au fichier : un logement loué à Marcel, une cave, une place. Marcel, au bail,
    loue aussi un box dont Zoé est propriétaire, et a quitté un autre logement."""
    with Session(moteur) as s:
        lots = {}
        for cle, numero, type_lot, nature in (
            ("logement", "301", TypeLot.appartement, NatureLot.logement),
            ("cave", "330", TypeLot.cave, NatureLot.cave),
            ("place", "460", TypeLot.parking, NatureLot.parking),
            ("box", "470", TypeLot.parking, NatureLot.parking),
            ("ancien", "120", TypeLot.appartement, NatureLot.logement),
        ):
            lots[cle] = Lot(numero=numero, type=type_lot, nature=nature, batiment_id=1)
        s.add_all(lots.values())
        s.flush()
        baux = {
            cle: LocationBail(
                lot_id=lots[cle].id,
                locataire_prenom="Marcel",
                locataire_nom="ROBIN",
                locataire_telephone=telephone,
                date_entree=date(2026, 9, 1),
                statut=statut,
            )
            for cle, telephone, statut in (
                ("logement", None, StatutBail.actif),
                ("box", "06 00 00 00 02", StatutBail.actif),
                ("ancien", None, StatutBail.termine),
            )
        }
        s.add_all(baux.values())
        s.commit()
        _copro_du_fichier(s, "ZELLER Odile", lots["logement"], lots["cave"], lots["place"])
        _copro_du_fichier(s, "DELMAS Zoé", lots["box"])
        garde = _badge(s, VIGIK, code="V-0001", lot=lots["logement"])
        remis = _badge(s, VIGIK, code="V-0002", lot=lots["logement"])
        remis.chez_locataire = True
        s.add_all([garde, remis, _badge(s, TELECOMMANDE, code="T-0003", lot=lots["place"])])
        s.commit()
        return {k: lot.id for k, lot in lots.items()} | {
            f"bail_{k}": bail.id for k, bail in baux.items()
        }


@pytest.fixture(name="http")
def _http(moteur, ids):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


def _fiche(http, reference: str) -> dict:
    reponse = http.get(f"/admin/fiches/sans-compte/{reference}")
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def test_la_recherche_mene_a_la_fiche_du_coproprietaire(http, ids):
    ligne = next(x for x in lignes_recherche(http) if x["titre"] == "Odile ZELLER")
    assert ligne["fiche_sans_compte"] == f"fichier-{ids['logement']}"
    fiche = _fiche(http, ligne["fiche_sans_compte"])
    assert (fiche["nom_affiche"], fiche["sources"]) == ("Odile ZELLER", ["fichier"])
    assert fiche["liens_libelles"] == ["Copropriétaire"]
    lots = {lot["nom_du_lot"]: lot for lot in fiche["lots"]}
    assert (
        list(lots)
        == ["Logement (lot\u00a0301)", "Cave (lot\u00a0330)", "Parking (lot\u00a0460)"]
        == ligne["liens"]
    )
    assert {lot["type_lien_libelle"] for lot in lots.values()} == {"Copropriétaire"}
    #  Son lot n'est qu'à elle : la fiche ne le lui redit pas. Son occupant mène à SA fiche.
    assert all(lot["coproprietaires"] == [] for lot in lots.values())
    [occupant] = lots["Logement (lot\u00a0301)"]["occupants"]
    assert occupant["fiche_sans_compte"] == f"bail-{ids['bail_logement']}"
    #  Le bail en cours de son logement, et tout badge de ses lots.
    assert [b["id"] for b in fiche["baux"]] == [ids["bail_logement"]]
    assert [a["code"] for a in fiche["acces"]] == ["V-0001", "V-0002", "T-0003"]


def test_la_fiche_du_locataire_reunit_ses_baux(http, ids):
    #  Chacune de ses références ouvre la même fiche.
    fiche, autre = (_fiche(http, f"bail-{ids[c]}") for c in ("bail_logement", "bail_box"))
    assert {**fiche, "reference": ""} == {**autre, "reference": ""}
    assert [lot["nom_du_lot"] for lot in fiche["lots"]] == [
        "Logement (lot\u00a0301)",
        "Parking (lot\u00a0470)",
    ]
    #  Le numéro que porte l'un de ses baux ; le bail quitté reste dans l'historique.
    assert fiche["telephones"] == ["06 00 00 00 02"]
    assert {b["lot_nom"] for b in fiche["baux"]} == {
        "Logement (lot\u00a0301)",
        "Parking (lot\u00a0470)",
        "Logement (lot\u00a0120)",
    }
    #  Seul le badge qui lui est remis est le sien.
    assert [a["code"] for a in fiche["acces"]] == ["V-0002"]
    #  Son nom, sur sa fiche, ne renvoie pas à lui-même ; ses propriétaires sont nommés.
    assert {b["locataire"]["fiche_sans_compte"] for b in fiche["baux"]} == {None}
    assert [p["nom"] for p in fiche["lots"][1]["coproprietaires"]] == ["Zoé DELMAS"]


def test_la_fiche_du_lot_dit_les_autres_lots_et_mene_aux_fiches(http, ids):
    personnes = {
        p["nom"]: p for p in http.get(f"/admin/fiches/lots/{ids['logement']}").json()["personnes"]
    }
    odile, marcel = personnes["Odile ZELLER"], personnes["Marcel ROBIN"]
    assert odile["autres_lots"] == ["Cave (lot\u00a0330)", "Parking (lot\u00a0460)"]
    assert marcel["autres_lots"] == ["Parking (lot\u00a0470)"]
    assert odile["lien_libelle"] == "Copropriétaire", "le fichier ne dit pas qu'elle y réside"
    assert _fiche(http, odile["fiche_sans_compte"])["nom_affiche"] == "Odile ZELLER"
    assert _fiche(http, marcel["fiche_sans_compte"])["nom_affiche"] == "Marcel ROBIN"
    #  Le locataire d'un bail terminé reste nommé, sans fiche à ouvrir.
    [bail] = http.get(f"/admin/fiches/lots/{ids['ancien']}").json()["baux"]
    assert (bail["locataire"]["nom"], bail["locataire"]["fiche_sans_compte"]) == (
        "Marcel ROBIN",
        None,
    )


def test_une_reference_qui_ne_designe_plus_personne_repond_404(moteur, http, ids):
    assert http.get(f"/admin/fiches/sans-compte/bail-{ids['bail_ancien']}").status_code == 404
    assert http.get("/admin/fiches/sans-compte/fichier-999999").status_code == 404
    #  Une forme inconnue est refusée avant toute lecture.
    assert http.get("/admin/fiches/sans-compte/Odile").status_code == 422
    #  Odile s'inscrit : son compte dit tout, la référence cesse de répondre.
    cave = f"/admin/fiches/sans-compte/fichier-{ids['cave']}"
    assert http.get(cave).status_code == 200
    with Session(moteur) as s:
        odile = compte(s, prefixe="odile", prenom="Odile", nom="ZELLER")
        s.flush()
        s.add(
            UserLot(
                user_id=odile.id, lot_id=ids["cave"], type_lien=TypeLien.propriétaire, actif=True
            )
        )
        s.commit()
    assert http.get(cave).status_code == 404


def test_un_compte_au_meme_nom_est_montre_sans_etre_affirme(moteur, http, ids):
    """Inscrite sur sa cave, Odile reste nommée par le fichier sur son logement : le nom ne
    prouve pas que c'est elle. La fiche reste ouverte, et mène au compte."""
    fiche = _fiche(http, f"fichier-{ids['logement']}")
    assert fiche["comptes_du_meme_nom"] == []
    with Session(moteur) as s:
        odile = compte(s, prefixe="odile", prenom="Odile", nom="Zeller")
        s.flush()
        s.add(
            UserLot(
                user_id=odile.id, lot_id=ids["cave"], type_lien=TypeLien.propriétaire, actif=True
            )
        )
        s.commit()
        odile_id = odile.id
    fiche = _fiche(http, f"fichier-{ids['logement']}")
    assert [p["id"] for p in fiche["comptes_du_meme_nom"]] == [odile_id]
    assert [lot["nom_du_lot"] for lot in fiche["lots"]] == [
        "Logement (lot\u00a0301)",
        "Parking (lot\u00a0460)",
    ]


def test_deux_homonymes_gardent_toutes_leurs_coordonnees(moteur, http, ids):
    """Deux baux au même nom, deux numéros : la fiche n'en choisit pas un, et dit sa limite."""
    with Session(moteur) as s:
        bail = s.get(LocationBail, ids["bail_logement"])
        bail.locataire_telephone, bail.locataire_email = "0600000003", "robin.a@exemple.test"
        s.add(bail)
        s.commit()
    fiche = _fiche(http, f"bail-{ids['bail_box']}")
    assert fiche["telephones"] == ["0600000003", "06 00 00 00 02"]
    assert fiche["courriels"] == ["robin.a@exemple.test"]
    assert "homonymes" in fiche["avertissement"]
    #  Le même numéro écrit autrement ne se dit qu'une fois ; un seul lot, aucune réserve.
    with Session(moteur) as s:
        bail = s.get(LocationBail, ids["bail_logement"])
        bail.locataire_telephone = "0600000002"
        s.add(bail)
        s.commit()
    assert _fiche(http, f"bail-{ids['bail_box']}")["telephones"] == ["0600000002"]
    assert _fiche(http, f"fichier-{ids['box']}")["avertissement"] is None


def test_la_recherche_compte_ce_que_la_fiche_liste(http, ids):
    lignes = [x for x in lignes_recherche(http) if x["sans_compte"]]
    assert len(lignes) == 3
    for ligne in lignes:
        fiche = _fiche(http, ligne["fiche_sans_compte"])
        assert ligne["nb_a_verifier"] == len(fiche["a_verifier"]), ligne["titre"]
        assert ligne["liens"] == [lot["nom_du_lot"] for lot in fiche["lots"]]
    assert any(x["nb_a_verifier"] for x in lignes), "rien à vérifier : mesure muette"
    sans = [x["titre"] for x in lignes_recherche(http, badge="false") if x["sans_compte"]]
    assert sans == ["Zoé DELMAS"]


def test_le_pdf_echappe_et_dit_d_ou_vient_le_nom(http, ids):
    fiche = FicheSansCompte.model_validate(_fiche(http, f"bail-{ids['bail_box']}"))
    fiche.nom_affiche = "Marcel <ROBIN>"
    html = html_fiche_sans_compte(fiche, site_nom="R", logo_png=None, langue="fr")
    assert "Fiche de Marcel &lt;ROBIN&gt;" in html and "<ROBIN>" not in html
    assert "Un bail en cours" in html and "Le fichier des lots" not in html
    assert "Logement (lot\u00a0301)" in html and "06 00 00 00 02" in html
