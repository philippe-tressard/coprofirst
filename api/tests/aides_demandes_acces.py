"""La scène des tests d'une demande de badge (#4370) : un conseil, un syndic, un copropriétaire et
son locataire, un logement au bâtiment 2, une place, et du stock.

Les gestes passent par les routes ; les courriels sont interceptés et se RENDENT par le vrai
modèle (`aides_envois.rendre`). Les noms sont inventés (dépôt public).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot, NatureLot
from app.models.core import Notification, RoleUtilisateur, StatutUtilisateur, Utilisateur
from app.models.gouvernance import MembreSyndic
from app.seed.patrimoine import poser_arborescence
from app.utils.demandes_acces import reglages
from app.utils.demandes_acces.reglages import PAR_BATIMENT, Reglages
from app.utils.types_acces import VIGIK
from tests.aides_badges import _badge, _lier, lot_de_nature
from tests.aides_envois import rendre
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import client_http
from tests.conftest import poser_quatre_batiments

SYNDIC = "syndic@exemple.test"


@dataclass
class Scene:
    moteur: object
    conseil: TestClient
    conseil_id: int
    admin: TestClient
    proprio: TestClient
    proprio_id: int
    locataire: TestClient
    locataire_id: int
    #: Le bâtiment 2, et un autre.
    batiment: int
    autre: int
    logement: int
    place: int
    #: (code du modèle, adresse, contexte) — dans l'ordre d'envoi.
    courriels: list = field(default_factory=list)
    #: Le relais refuse : `send_email` rend `False`.
    refuse: bool = False

    def session(self) -> Session:
        return Session(self.moteur)

    def badge(self, type_acces=VIGIK, code="V-1", *, batiment=None, lot=None, a=None, **champs):
        """Un badge au registre ; sans lot ni porteur, il est en stock (de `batiment`)."""
        with self.session() as s:
            objet = _badge(s, type_acces, code=code, **champs)
            objet.lot_id, objet.user_id = lot, a
            if batiment:
                objet.perimetre_cible = f'["bat:{batiment}"]'
            s.add(objet)
            s.commit()
            return objet.id

    def demander(self, qui=None, *, lot=None, type="vigik", attendu=201, **corps) -> dict:
        r = (qui or self.proprio).post(
            "/acces/commandes", json={"lot_id": lot or self.logement, "type": type, **corps}
        )
        assert r.status_code == attendu, r.text
        return r.json()

    def lire(self, demande: int) -> dict:
        r = self.conseil.get(f"/acces/demandes/{demande}")
        assert r.status_code == 200, r.text
        return r.json()

    def geste(self, demande: int, etape: str, attendu: int = 200, **corps) -> dict:
        r = self.conseil.post(f"/acces/demandes/{demande}/{etape}", json=corps)
        assert r.status_code == attendu, r.text
        return r.json()

    def jusqu_a_la_remise(self, demande: int, *codes: str, lieu="bal_demandeur") -> dict:
        self.geste(demande, "codes", codes=list(codes))
        self.geste(demande, "affectation")
        self.geste(demande, "site")
        return self.geste(
            demande, "remise", remis_par_id=self.conseil_id, le="2026-12-30", lieu=lieu
        )

    def recus(self, code: str) -> list[tuple[str, dict]]:
        return [(a, ctx) for c, a, ctx in self.courriels if c == code]

    def cloches(self, user_id: int) -> list[Notification]:
        with self.session() as s:
            return list(
                s.exec(select(Notification).where(Notification.destinataire_id == user_id)).all()
            )

    def stock(self) -> dict[tuple[str, int | None], dict]:
        r = self.conseil.get("/acces/stock")
        assert r.status_code == 200, r.text
        return {(li["type"], li["batiment_id"]): li for li in r.json()["lignes"]}

    def compter(self, codes: str = "", *, batiment=None, type="vigik", **corps) -> dict:
        """« Ajouter au stock » : une case, un code par ligne."""
        case = {"type": type, "batiment_id": batiment, "codes": codes}
        r = self.conseil.post("/acces/stock", json={"entrees": [case], **corps})
        assert r.status_code == 200, r.text
        return r.json()


def corps_rendu(code: str, contexte: dict) -> str:
    """Le corps français de ce courriel, les libellés à langue calculés."""
    from app.utils.email.langue_envoi import resoudre

    return rendre(code, resoudre(contexte, "fr"))[1]


@pytest.fixture(name="scene")
def scene_fixture(moteur, monkeypatch) -> Scene:
    """S'importe avec `moteur_et_batiments_fixture` : la base branchée, quatre bâtiments."""
    conseil, conseil_id = client_http(moteur, RoleUtilisateur.conseil_syndical, nom="Durand")
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    proprio, proprio_id = client_http(
        moteur,
        RoleUtilisateur.propriétaire,
        nom="Martin",
        statut=StatutUtilisateur.copropriétaire_bailleur,
    )
    locataire, locataire_id = client_http(
        moteur, RoleUtilisateur.résident, nom="Bernard", statut=StatutUtilisateur.locataire
    )
    with Session(moteur) as s:
        batiments = poser_quatre_batiments(s)
        poser_arborescence(s)
        logement = lot_de_nature(s, "214", NatureLot.logement, batiment_id=batiments[1])
        place = lot_de_nature(s, "50", NatureLot.parking)
        for lot in (logement, place):
            _lier(s, s.get(Utilisateur, proprio_id), lot)
        s.add(
            MembreSyndic(
                genre="Mme", prenom="Alix", nom="Lambert", email=SYNDIC, est_principal=True
            )
        )
        s.commit()
        scene = Scene(
            moteur=moteur,
            conseil=conseil,
            conseil_id=conseil_id,
            admin=admin,
            proprio=proprio,
            proprio_id=proprio_id,
            locataire=locataire,
            locataire_id=locataire_id,
            batiment=batiments[1],
            autre=batiments[2],
            logement=logement.id,
            place=place.id,
        )

    async def _envoyer(code, to, context, *_, **champs) -> bool:
        if not scene.refuse:
            scene.courriels.append((code, to, context))
        return not scene.refuse

    monkeypatch.setattr("app.utils.email.send_email", _envoyer)
    monkeypatch.setattr("app.utils.email.envoi_actif", lambda _session: True)
    return scene


def louer(scene: Scene) -> int:
    """Le logement est loué : le locataire l'occupe, son bailleur paie."""
    with scene.session() as s:
        _lier(s, s.get(Utilisateur, scene.locataire_id), s.get(Lot, scene.logement), "locataire")
        bail = LocationBail(
            lot_id=scene.logement,
            bailleur_id=scene.proprio_id,
            locataire_id=scene.locataire_id,
            date_entree=il_y_a_jours(100).date(),
        )
        s.add(bail)
        s.commit()
        return bail.id


def regler(scene: Scene, **champs) -> None:
    """Les réglages de la copropriété, posés comme l'écran les pose."""
    valeurs = {
        "prix": {"vigik": 1200, "telecommande": 3267},
        "site": {"vigik": "", "telecommande": "Intratone"},
        "stock_vigik": PAR_BATIMENT,
        "seuil": 2,
        **champs,
    }
    with scene.session() as s:
        reglages.ecrire(s, Reglages(**valeurs))
        s.commit()


__all__ = [
    "SYNDIC",
    "Scene",
    "corps_rendu",
    "louer",
    "regler",
    "scene_fixture",
]
