"""La scène des tests du plan des lots, et les gestes de l'éditeur (#3931).

La scène est inventée (spec, règle 1) : un bâtiment de 20 × 10 m tourné de 30° dans le repère de
la résidence, un second à côté, et des lots de numéros quelconques.

`from tests.aides_plan_niveaux import fixture_scene_du_plan  # noqa: F401 — la fixture `scene``.
"""

from __future__ import annotations

import json
import math
from importlib import import_module

import pytest
from sqlmodel import Session

from app.models.charges import CleDeCharges, QuotePartLot
from app.models.copropriete import Batiment, Copropriete, Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur
from app.models.perimetre import Perimetre
from app.models.plan import PlanBatiment, PlanRepere
from app.utils import batiment_du_lot, horloge
from app.utils.perimetres import libelles
from app.utils.perimetres.arbre import _lire as arbre_lu
from app.utils.plan import niveaux
from tests.aides_http import base_http, client_http


def rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def tourne(points, angle, dx=0.0, dy=0.0):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [(round(dx + x * c - y * s, 2), round(dy + x * s + y * c, 2)) for x, y in points]


@pytest.fixture(name="scene")
def fixture_scene_du_plan(monkeypatch):
    """(base, admin, conseil, copropriétaire, identifiants) — un bâtiment tourné et ses lots."""
    with base_http(cles_etrangeres=True) as base:
        yield from _scene(base, monkeypatch)


@pytest.fixture(name="desservie")
def fixture_scene_desservie(scene, monkeypatch):
    """Les deux ascenseurs de la scène, rangés chacun sous le nœud de son bâtiment."""
    base, *_, ids = scene
    with Session(base) as s:
        for rang in "12":
            noeud = Perimetre(
                code=f"essai:bat{rang}", libelle=f"B{rang}", batiment_id=ids[f"bat{rang}"]
            )
            s.add(noeud)
            s.flush()
            s.get(Perimetre, ids[f"asc{rang}"]).parent_id = noeud.id
        s.commit()
        noeuds = arbre_lu(s)
    for module in (batiment_du_lot, import_module("app.utils.perimetres.arbre")):
        monkeypatch.setattr(module, "arbre", lambda: noeuds)
    return scene


def _scene(base, monkeypatch):
    with Session(base) as s:
        copro = Copropriete(nom="Résidence d'essai", adresse="1 rue Inventée")
        s.add(copro)
        s.flush()
        bat1, bat2 = (Batiment(numero=n, copropriete_id=copro.id) for n in "12")
        haut = Perimetre(code="essai:asc1", libelle="Ascenseur 1", desserte="circulation")
        bas = Perimetre(code="essai:asc2", libelle="Ascenseur 2", desserte="circulation")
        s.add_all([bat1, bat2, haut, bas])
        s.flush()
        s.add(PlanRepere(longitude=1.5, latitude=46.5, angle=0.0, lu_le=horloge.maintenant()))
        s.add(
            PlanBatiment(
                batiment_id=bat1.id,
                reference="B1",
                contour=json.dumps(tourne(rect(-10, -5, 10, 5), 30, 100, 50)),
            )
        )
        s.add(
            PlanBatiment(
                batiment_id=bat2.id,
                reference="B2",
                contour=json.dumps(tourne(rect(15, -5, 35, 5), 30, 100, 50)),
            )
        )

        def lot(numero, etage, nature=NatureLot.logement, bat=bat1, **k):
            objet = Lot(
                batiment_id=bat.id if bat else None,
                numero=numero,
                etage=etage,
                nature=nature,
                type=TypeLot.parking if nature == NatureLot.parking else TypeLot.appartement,
                **k,
            )
            s.add(objet)
            s.flush()
            return objet.id

        ids = {
            "bat1": bat1.id,
            "bat2": bat2.id,
            "asc1": haut.id,
            "asc2": bas.id,
            "l1": lot("901", 1, numero_usage="1"),
            "l2": lot("902", 1, numero_usage="2"),
            "l3": lot("903", 2),
            "p1": lot("951", -1, NatureLot.parking, None, circulation_perimetre_id=haut.id),
            "p2": lot("952", -1, NatureLot.parking, None, circulation_perimetre_id=bas.id),
        }
        s.commit()
        noeuds = arbre_lu(s)
    #  L'arbre se lit d'ordinaire dans la base de l'application : ici, celui de la scène.
    for module in (niveaux, libelles):
        monkeypatch.setattr(module, "arbre", lambda: noeuds)
    clients = [
        client_http(base, role)[0]
        for role in (
            RoleUtilisateur.admin,
            RoleUtilisateur.conseil_syndical,
            RoleUtilisateur.propriétaire,
        )
    ]
    yield base, *clients, ids


def creer_niveau(admin, **corps):
    r = admin.post("/plan/niveaux", json=corps)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def enregistrer_niveau(admin, niveau_id, zones, **corps):
    lu = admin.get(f"/plan/niveaux/{niveau_id}").json()
    r = admin.put(
        f"/plan/niveaux/{niveau_id}",
        json={"revision": lu["revision"], "contours": lu["contours"], "zones": zones, **corps},
    )
    assert r.status_code == 200, r.text
    return r.json()


def un_lot_dessine(admin, ids) -> int:
    """Le premier étage du bâtiment 1, où le lot `l1` occupe la moitié gauche."""
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    enregistrer_niveau(admin, n, [zone_saisie("lot", -10, -5, 0, 5, ids["l1"])])
    return n


def zone_saisie(nature, x1, y1, x2, y2, *lots, **k):
    return {"nature": nature, "points": rect(x1, y1, x2, y2), "lot_ids": list(lots), **k}


def poser_les_parts(base, valeurs, code="generale", denominateur=1000):
    """Une clé de charges, et la part de chaque lot."""
    with Session(base) as s:
        cle = CleDeCharges(code=code, libelle=code, denominateur=denominateur)
        s.add(cle)
        s.flush()
        for lot_id, n in valeurs.items():
            s.add(QuotePartLot(lot_id=lot_id, cle_id=cle.id, numerateur=n))
        s.commit()
