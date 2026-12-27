"""Le dossier d'essai des fiches du conseil (#3780) — partagé par `test_fiches_cs.py` et
`test_fiches_cs_pdf.py` : un même dossier, lu en JSON par l'un, rendu en HTML par l'autre.
"""

from __future__ import annotations

from datetime import date

from sqlmodel import Session

from app.models.communaute import OptionSondage, Sondage, VoteSondage
from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import LocationBail, StatutUtilisateur, TypeLien, UserLot
from app.utils.acces_personne_exterieure import PersonneExterieureBody, remettre
from app.utils.types_acces import VIGIK
from tests.aides_affaire import affaire_en_base
from tests.aides_badges import _badge, _copro_du_fichier
from tests.aides_base import compte


def dossier_d_essai(moteur) -> dict:
    """Une bailleresse, son logement loué à un locataire SANS compte, un badge commenté,
    une place que seul le fichier des lots attribue, une affaire et un vote."""
    with Session(moteur) as s:
        claire = compte(
            s,
            prefixe="claire",
            prenom="Claire",
            nom="MERCIER",
            telephone="06 00 00 00 01",
            statut=StatutUtilisateur.copropriétaire_bailleur,
        )
        logement = Lot(
            numero="214",
            type=TypeLot.appartement,
            nature=NatureLot.logement,
            etage=3,
            batiment_id=1,
        )
        place = Lot(numero="450", type=TypeLot.parking, nature=NatureLot.parking, batiment_id=2)
        cave = Lot(numero="412", type=TypeLot.cave, nature=NatureLot.cave, batiment_id=1)
        s.add_all([logement, place, cave])
        s.flush()
        s.add(
            UserLot(user_id=claire.id, lot_id=logement.id, type_lien=TypeLien.bailleur, actif=True)
        )
        s.add(
            UserLot(user_id=claire.id, lot_id=cave.id, type_lien=TypeLien.propriétaire, actif=True)
        )
        s.add(
            LocationBail(
                lot_id=logement.id,
                bailleur_id=claire.id,
                locataire_prenom="Paul",
                locataire_nom="ROUSSEL",
                locataire_email="paul.roussel@exemple.test",
                locataire_telephone="06 00 00 00 02",
                date_entree=date(2026, 9, 1),
                notes="Caution <b>versée</b>",
            )
        )
        s.commit()
        _copro_du_fichier(s, "LAMBERT Sophie", place)
        badge = _badge(s, VIGIK, code="V-0042", lot=logement)
        badge.commentaire = "Remis en main propre <script>"
        #  Confié par le lot à une personne extérieure (#3777) : la fiche la nomme.
        remettre(
            s,
            badge,
            PersonneExterieureBody(
                fonction="Infirmière", nom="Inès <DUPONT>", telephone="06 00 00 00 03"
            ),
            claire,
        )
        sondage = Sondage(question="Repeindre le hall ?")
        s.add_all([badge, sondage])
        s.flush()
        option = OptionSondage(sondage_id=sondage.id, libelle="Oui, en vert sapin")
        s.add(option)
        s.flush()
        s.add(VoteSondage(sondage_id=sondage.id, option_id=option.id, user_id=claire.id))
        s.commit()
        ids = {"claire": claire.id, "logement": logement.id, "place": place.id, "cave": cave.id}
    affaire_en_base(moteur, ids["claire"])
    return ids


def lignes_recherche(http, **filtres) -> list[dict]:
    """Les lignes de `GET /admin/fiches/recherche` pour ces filtres — la réponse doit être 200."""
    reponse = http.get("/admin/fiches/recherche", params=filtres)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()["lignes"]


def cles(valeur) -> set[str]:
    """Tous les noms de champs d'une réponse, à toute profondeur."""
    if isinstance(valeur, dict):
        return set(valeur) | {c for v in valeur.values() for c in cles(v)}
    if isinstance(valeur, list):
        return {c for v in valeur for c in cles(v)}
    return set()
