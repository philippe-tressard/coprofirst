"""Juger un fichier servi ne coûte pas une requête par table qui cite des fichiers (#3429).

Caddy demande `/auth/verifier-acces` avant chaque fichier de `/uploads/*` — douze
photos, douze appels. `porteurs_du_fichier` jouait un `LIKE` par entrée de `PORTEURS`
(neuf), lignes entières chargées, même quand la première table avait répondu.

## Ce que ce fichier tient

- le nombre de requêtes d'un appel ne dépend pas du nombre d'entrées de `PORTEURS` :
  le même quand on les triple ;
- il reste sous `PLAFOND`, une constante déclarée ;
- le verdict ne change pas (`test_acces_fichiers_porteur.py` le tient en entier).
"""

from __future__ import annotations

import json
import uuid

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, Ticket
from app.utils.visibility import fichiers as regle
from tests.aides_http import base_http, client_http
from tests.aides_requetes import compteur, repetees

pytestmark = pytest.mark.avec_base

#: Les requêtes d'un appel pour un fichier porté par une affaire : le compte (lecture
#: de la session), les citations de toutes les tables en une requête, la ligne qui
#: cite. Mesuré le 13/12/2026 : 10 avant #3429 (un `LIKE` par porteur), 3 après.
PLAFOND = 3


def _requetes(monkeypatch, porteurs) -> tuple[int, list[str]]:
    monkeypatch.setattr(regle, "PORTEURS", porteurs)
    with base_http() as moteur:
        http, auteur_id = client_http(moteur, RoleUtilisateur.résident)
        cle = f"fichiers/{uuid.uuid4().hex}_photo.jpg"
        with Session(moteur) as s:
            s.add(
                Ticket(
                    numero=f"T-{uuid.uuid4().hex[:8]}",
                    titre="Fuite au sous-sol",
                    description="<p>Constat</p>",
                    auteur_id=auteur_id,
                    photos_urls=json.dumps([f"/uploads/{cle}"]),
                )
            )
            s.commit()
        with compteur(moteur) as vues:
            code = http.get(
                "/auth/verifier-acces", headers={"X-Forwarded-Uri": f"/uploads/{cle}"}
            ).status_code
        return code, vues


def test_le_compte_ne_depend_pas_du_nombre_de_porteurs(monkeypatch):
    porteurs = regle.PORTEURS
    code, une_fois = _requetes(monkeypatch, porteurs)
    code_triple, trois_fois = _requetes(monkeypatch, porteurs * 3)
    assert code == code_triple == 204, "l'auteur lit la photo de son affaire"
    assert len(une_fois) == len(trois_fois), (
        f"{len(une_fois)} requêtes pour {len(porteurs)} porteurs, {len(trois_fois)} pour "
        f"trois fois plus : une requête par porteur (#3429). Les plus répétées :\n"
        f"{repetees(trois_fois)}"
    )
    assert len(une_fois) <= PLAFOND, (
        f"{len(une_fois)} requêtes pour juger un fichier, plafond {PLAFOND} :\n{repetees(une_fois)}"
    )
