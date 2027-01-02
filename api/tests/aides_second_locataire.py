"""Un logement, ses locataires et la route du conseil, pour les tests du second locataire (#4323)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pytest
from sqlmodel import select

from app.models.core import (
    ConfigSite,
    LocationBail,
    LotImport,
    Notification,
    RoleUtilisateur,
    StatutUtilisateur,
    TypeLien,
    TypeLot,
    UserLot,
    Utilisateur,
)
from app.utils import horloge
from app.utils.rattachement_locataire import lier_locataire
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_location import lot_neuf

ROUTE = "/admin/seconds-locataires"
IL_Y_A_LONGTEMPS = datetime(2020, 1, 15)
PROPRIETAIRE = "MARTIN Paul"


@pytest.fixture(name="cs")
def cs_fixture(moteur):
    """Le conseil syndical, devant l'API."""
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


def au_fichier(s, lot, proprietaire=PROPRIETAIRE) -> None:
    """Le fichier des lots dit à qui est ce lot."""
    s.add(
        LotImport(numero=lot.numero, type_raw="AP", nom_coproprietaire=proprietaire, lot_id=lot.id)
    )
    s.commit()


def logement(s, numero="12", nature=TypeLot.appartement):
    lot = lot_neuf(s, numero)
    lot.type = nature
    s.add(lot)
    au_fichier(s, lot)
    return lot


def locataire(s, nom="Durand", prenom="Luc", *lots, **champs) -> Utilisateur:
    """Un locataire inscrit ; `lots` : ceux qu'il a, badges compris."""
    qui = compte(
        s,
        nom=nom,
        prenom=prenom,
        **{
            "statut": StatutUtilisateur.locataire,
            "nom_proprietaire": "Martin",
            "cree_le": IL_Y_A_LONGTEMPS,
            **champs,
        },
    )
    if lots:
        lier_locataire(s, qui.id, list(lots))
        s.commit()
    return qui


def lire(cs) -> list[dict]:
    reponse = cs.get(ROUTE)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def refs(cas: dict) -> dict:
    return {"ancien": cas["ancien"]["ref"], "nouveau": cas["nouveau"]["ref"]}


def bailleur(s, *lots) -> int:
    b = compte(s, nom="Martin", prenom="Paul", statut=StatutUtilisateur.copropriétaire_bailleur)
    for lot in lots:
        s.add(UserLot(user_id=b.id, lot_id=lot.id, type_lien=TypeLien.bailleur, actif=True))
    s.commit()
    return b.id


def gestionnaire(s) -> int:
    g = compte(s, nom="Site", prenom="Alix", roles_json=RoleUtilisateur.admin.value)
    g.role = RoleUtilisateur.admin
    s.add(g)
    s.add(ConfigSite(cle="site_manager_user_id", valeur=str(g.id)))
    s.commit()
    return g.id


def nouveau(s, **champs) -> Utilisateur:
    return locataire(s, "Leroy", "Zoé", cree_le=horloge.maintenant(), **champs)


def lots_de(s, qui: int) -> set[int]:
    return {
        ul.lot_id for ul in s.exec(select(UserLot).where(UserLot.user_id == qui, UserLot.actif))
    }


def alertes(s, titre="Second locataire à confirmer") -> list[str]:
    """Ce que le gestionnaire du site en a reçu."""
    return [n.corps for n in s.exec(select(Notification)).all() if n.titre == titre]


def ajouter_au_fichier(moteur, qui: int, lots: set[int]) -> None:
    """Le geste qu'une alerte nomme : l'ajouter aux occupants, dans Admin › Imports."""
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    for ligne in admin.get("/lots/admin/imports").json():
        if ligne["lot_id"] in lots:
            chemin = f"/lots/admin/imports/{ligne['id']}"
            occupant = {"user_id": qui, "type_lien": "locataire"}
            assert admin.patch(chemin, json={"utilisateurs": [occupant]}).status_code == 200
            assert admin.post(f"{chemin}/resoudre").status_code == 200


def siens(cs, qui: int) -> list[dict]:
    """Ce que l'écran offre de décider de cette personne, qui n'a encore aucun lot."""
    return [c for c in lire(cs) if c["nouveau"]["ref"] == f"compte:{qui}" and not c["rattache"]]


@dataclass(frozen=True)
class Demande:
    """Des lots du même propriétaire : `D` et `M`, ceux que Luc Durand et Anne Morel louent ;
    `demandes`, ceux que la nouvelle dit louer. Le reste est libre."""

    natures: tuple[TypeLot, ...]
    durand: tuple[int, ...] = (0,)
    morel: tuple[int, ...] = ()
    demandes: tuple[int, ...] = (0, 1)
    #: Parmi eux, ceux que sa réponse donne sans attendre.
    donnes: tuple[int, ...] = ()
    #: Luc Durand a un bail sur ce qu'il loue : lié à son compte, ou saisi à son nom seulement.
    bail: str = ""
    #: Le nombre de cas que l'écran du conseil en montre.
    montres: int = 1
    #: L'alerte y renvoie-t-elle ? Seulement s'il donne tout ce qui est demandé.
    a_l_ecran: bool = False

    def poser(self, s) -> list[int]:
        lots = [logement(s, str(12 + i), nature) for i, nature in enumerate(self.natures)]
        a_luc = [lots[i] for i in self.durand]
        luc = None if self.bail == "sans compte" else locataire(s, "Durand", "Luc", *a_luc).id
        if self.bail:
            nomme = {} if luc else {"locataire_nom": "Durand", "locataire_prenom": "Luc"}
            s.add_all(LocationBail(lot_id=lot.id, locataire_id=luc, **nomme) for lot in a_luc)
        if self.morel:
            locataire(s, "Morel", "Anne", *(lots[i] for i in self.morel))
        s.commit()
        return [lots[i].id for i in self.demandes]


_LOGEMENT, _CAVE = TypeLot.appartement, TypeLot.cave
DEMANDES = {
    "un seul logement": Demande((_LOGEMENT,), demandes=(0,), a_l_ecran=True),
    "deux logements": Demande((_LOGEMENT, _LOGEMENT), demandes=(0,), montres=0),
    "logement loué, cave libre": Demande((_LOGEMENT, _CAVE)),
    "logement sous bail, cave libre": Demande((_LOGEMENT, _CAVE), bail="avec compte"),
    "logement sous bail saisi, cave libre": Demande((_LOGEMENT, _CAVE), bail="sans compte"),
    "logement libre, cave louée": Demande((_LOGEMENT, _CAVE), durand=(1,), donnes=(0,), montres=0),
    "logement et cave au même": Demande((_LOGEMENT, _CAVE), durand=(0, 1), a_l_ecran=True),
    "deux lots, deux locataires": Demande((_LOGEMENT, _CAVE), morel=(1,)),
    "logement partagé, deux caves": Demande(
        (_LOGEMENT, _CAVE, _CAVE), durand=(0, 1), morel=(0, 2), demandes=(0, 1, 2), montres=2
    ),
}
