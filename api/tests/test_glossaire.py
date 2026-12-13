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

import pytest

from app.contrat import constantes_clients as cc
from app.contrat import glossaire as publication
from app.utils.glossaire import INSTITUTIONS_BRITANNIQUES, TERMES
from tests import aides_glossaire
from tests.aides_http import base_http, client_http
from tests.conftest import racine_depot

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3444)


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
    assert TERMES["syndic"].en == "managing agent"
    assert TERMES["reglement_de_copropriete"].en == "co-ownership rules"
    assert TERMES["residence"].en == "residence"


def test_le_glossaire_v2_de_la_relecture_du_11_12_2026():
    """#3344. `cs` valait « council » jusque-là : le test précédent l'affirmait, et
    décrivait le défaut (au Royaume-Uni, « council » est la collectivité locale)."""
    attendus = {
        "affiche_de_hall": "hall notice",
        "budget_previsionnel": "annual budget",
        "diagnostics": "property reports",
        "tantiemes": "co-ownership shares",
        "cs": "co-owners' council",
        "badge": "access fob",
        "compte_rendu_d_execution": "run report",
        "mandataire_en_ag": "proxy holder",
        "telecommande_de_portail": "gate remote",
    }
    assert {cle: TERMES[cle].en for cle in attendus} == attendus
    assert TERMES["ag"].court == "Meeting" and "GM" in TERMES["ag"].retirees
    assert TERMES["tantiemes"].court == "shares"


def test_une_forme_courte_est_courte_et_jamais_une_institution():
    for cle, terme in TERMES.items():
        if terme.court is None:
            continue
        assert len(terme.court) < len(terme.en), f"{cle} : forme courte plus longue"
        mots = set(re.findall(r"[a-z]+", terme.court.lower()))
        assert not mots & INSTITUTIONS_BRITANNIQUES, f"{cle} : « {terme.court} » homonyme"


def test_une_forme_retiree_n_est_jamais_admise():
    """Une traduction retirée ne se lit pas dans une forme admise, sinon le contrôle
    refuserait la traduction elle-même : « council » est masqué dans « co-owners' council »."""
    for cle, terme in TERMES.items():
        for forme in terme.retirees:
            assert aides_glossaire.formes_retirees(forme) == [forme], f"{cle} : {forme}"
        for admise in aides_glossaire.formes_admises(dataclasses.asdict(terme)):
            assert aides_glossaire.formes_retirees(admise) == [], f"{cle} : {admise}"


def test_un_champ_facultatif_absent_ne_part_pas():
    """Jamais `null` publié : un `null` devenu texte serait un changement de forme."""
    publie = publication.lire()
    assert "court" not in publie["syndic"] and publie["ag"]["court"] == "Meeting"
    assert all(None not in t.values() for t in publie.values())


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


def test_une_variable_n_est_pas_un_terme():
    """« {titre} introuvable » ne dit pas « titre » : la variable porte une valeur, pas un
    mot (#3368). Le terme écrit hors de la variable se lit encore."""
    assert aides_glossaire.fautes_de_terme("Le {lot} est clos", "The {lot} is closed") == []
    assert aides_glossaire.fautes_de_terme("Le lot {lot}", "The flat {lot}") != []


def test_le_pluriel_d_un_terme_anglais_compose_porte_sur_chaque_mot():
    """« calls for funds » dit « call for funds » : le juge ne retirait qu'un -s final de la
    forme admise, et refusait le pluriel du premier mot (#3376). Un autre terme reste refusé."""
    assert aides_glossaire.forme_employee("The calls for funds", "call for funds")
    assert not aides_glossaire.forme_employee("callers for fun", "call for funds")
    assert aides_glossaire.fautes_de_terme("Les appels de fonds", "The calls for funds") == []
    assert aides_glossaire.fautes_de_terme("Les appels de fonds", "The payment requests") != []
