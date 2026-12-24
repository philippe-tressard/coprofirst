"""Uvicorn ne tient PAS de journal d'accès (#1300, arbitré le 25/09/2026).

Uvicorn écrit une ligne par requête, avec l'adresse du client. Aujourd'hui elle vaut
celle de Caddy (`172.18.0.5`) : la ligne ne sert à rien. Le jour où l'API lira
l'adresse réelle (`--proxy-headers`, le reste de #1300), chaque ligne porterait
l'adresse IP d'un résident — une donnée personnelle, conservée dans les journaux
Docker (`CLAUDE.md` : « jamais de donnée personnelle dans une ligne de journal »).

Les erreurs restent journalisées : une exception non gérée passe par
`uvicorn.error`, que le point 6 du pré-check compte (`MOTIF_ERREURS_API`).
"""

from __future__ import annotations

import logging
import pathlib
import re

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.utils import limiter as limites
from tests.aides_sources import modules_app

_START = pathlib.Path(__file__).resolve().parents[1] / "start.sh"


def _lancement() -> str:
    lignes = [
        ligne
        for ligne in _START.read_text(encoding="utf-8").splitlines()
        if "uvicorn " in ligne and ligne.strip().startswith("exec")
    ]
    assert len(lignes) == 1, f"lancement d'uvicorn introuvable ou multiple dans start.sh : {lignes}"
    return lignes[0]


def test_uvicorn_est_lance_sans_journal_d_acces():
    assert "--no-access-log" in _lancement().split(), (
        "uvicorn tiendrait un journal d'accès : une ligne par requête, avec l'adresse du "
        "client — une donnée personnelle dès que l'API lira l'adresse réelle (#1300)."
    )


def test_une_limite_atteinte_ne_dit_ni_l_adresse_ni_le_chemin(caplog):
    """slowapi écrit à chaque 429 l'adresse du client et le chemin reçu ; son journal
    remonte à celui de l'API (#3900). Le vrai slowapi, le filtre posé par `limiter`."""
    essai = Limiter(key_func=limites.get_remote_address)
    app = FastAPI()
    app.state.limiter = essai
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.get("/lien/{jeton}")
    @essai.limit("1/minute")
    def lien(request: Request, jeton: str):
        return "ok"

    with caplog.at_level(logging.INFO, logger="slowapi"), TestClient(app) as client:
        codes = [client.get("/lien/jeton-secret").status_code for _ in range(2)]
    assert codes == [200, 429]
    lignes = [r.getMessage() for r in caplog.records if r.name == "slowapi"]
    assert lignes == ["Limite de débit atteinte : 1 per 1 minute"], lignes


#: Ce qui lit l'adresse REÇUE, ou la route DÉCLARÉE (sans le préfixe du paquet).
LECTURE_DIRECTE = re.compile(r"""\brequest\.url\b|\.url\.path\b|scope(?:\.get\(|\[)["']route["']""")


def test_la_route_d_une_requete_se_lit_par_route_servie():
    """🔒 `route_servie` est la seule lecture : deux modules avaient chacun la leur, l'un
    perdait le préfixe du paquet, l'autre journalisait le chemin reçu (#3900)."""
    assert LECTURE_DIRECTE.search('request.scope.get("route")')
    assert LECTURE_DIRECTE.search("requete.url.path")
    lecteurs = [m.rel for m in modules_app() if LECTURE_DIRECTE.search(m.source)]
    assert lecteurs == ["route_servie.py"], (
        f"{lecteurs} : passer par `route_servie.gabarit` ou `route_effective`"
    )


CREE_UN_MOTEUR = re.compile(r"\b(?:create_engine|engine_from_config)\(")


def test_qui_cree_un_moteur_charge_la_garde_des_erreurs_sql():
    """🔒 `erreurs_sql` tait les valeurs d'une requête refusée sur TOUS les moteurs du
    processus, à la condition d'y être importé — un outil lancé seul compris."""
    alembic = pathlib.Path(__file__).resolve().parents[1]
    sources = {m.rel: m.source for m in modules_app()} | {
        str(p.relative_to(alembic)): p.read_text(encoding="utf-8")
        for p in alembic.glob("alembic*/env.py")
    }
    createurs = {rel for rel, source in sources.items() if CREE_UN_MOTEUR.search(source)}
    assert {"database.py", "dialecte.py", "alembic/env.py"} <= createurs, createurs
    sans = [r for r in sorted(createurs) if "from app import erreurs_sql" not in sources[r]]
    assert not sans, f"{sans} : ajouter `from app import erreurs_sql`"
