"""Le glossaire unique du vocabulaire de copropriété (#3296, décision du 09/12/2026, #3291).

Un terme français → UN terme anglais, pour le serveur, les apps et le site : la table
vit dans `app/utils/glossaire.py`, se publie dans `api/app/contrat/glossaire.json`
(joint à la release à côté de `constantes-clients.json`) et se sert par la route
publique `GET /glossaire`. Sa version se calcule comme celle des constantes : un
terme ajouté ou reformulé la fait monter d'une mineure ; un terme retiré s'annonce.
"""

from __future__ import annotations

import dataclasses
import json
import re

from app.contrat import constantes_clients as cc
from app.contrat import glossaire as publication
from app.utils.glossaire import TERMES
from tests.aides_http import base_http, client_http
from tests.conftest import racine_depot


def test_la_reference_est_celle_que_le_code_produit():
    assert publication.juger() == []


def test_chaque_terme_a_une_cle_francaise_et_ses_deux_langues():
    for cle, terme in TERMES.items():
        assert re.fullmatch(r"[a-z][a-z0-9_]*", cle), f"{cle} : clé en snake_case ASCII"
        for champ in ("fr", "en", "quoi"):
            valeur = getattr(terme, champ)
            assert valeur and valeur == valeur.strip(), f"{cle}.{champ} vide ou mal bordé"
        langues = dataclasses.asdict(terme)
        assert langues["fr"] != langues["en"], f"{cle} : anglais non traduit"


def test_les_divergences_tranchees_le_09_12_2026():
    """Arbitrage par le compte des emplois (`standards/11` §8) : le site employait
    « co-owners' council » une vingtaine de fois, le menu du front « Board space » une."""
    assert TERMES["conseil_syndical"].en == "co-owners' council"
    assert TERMES["cs"].en == "council"
    assert TERMES["syndic"].en == "managing agent"
    assert TERMES["reglement_de_copropriete"].en == "co-ownership rules"
    assert TERMES["residence"].en == "residence"


def test_la_route_publique_sert_la_reference():
    servie = json.loads(publication.REFERENCE.read_text(encoding="utf-8"))
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        r = http.get("/glossaire")
    assert r.status_code == 200
    assert r.json() == servie
    assert servie["format"] == publication.FORMAT and re.fullmatch(
        r"\d+\.\d+\.\d+", servie["version"]
    )
    assert set(servie["termes"]) == set(TERMES)


def test_le_glossaire_part_avec_la_release():
    lib = (racine_depot() / "scripts/ci/lib-contrat-version.sh").read_text(encoding="utf-8")
    depuis = lib.split("FICHIERS_CONTRAT_DEPUIS=(", 1)[1].split(")", 1)[0]
    assert "api/app/contrat/glossaire.json" in depuis


def test_un_terme_reformule_est_une_mineure_et_un_terme_retire_un_refus():
    ancien = {"syndic": {"fr": "syndic", "en": "managing agent", "quoi": "q"}}
    reformule = {"syndic": {"fr": "syndic", "en": "property manager", "quoi": "q"}}
    assert cc.refus(ancien, reformule, {}) == []
    assert cc.version_suivante("1.0.0", ancien, reformule) == "1.1.0"
    assert cc.refus(ancien, {}, {}) == ["syndic : retirée ou de forme changée, sans annonce"]
