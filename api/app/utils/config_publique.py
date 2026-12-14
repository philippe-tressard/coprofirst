"""Les clés CALCULÉES que `GET /config` publie — jamais lues en base, jamais saisies.

Chacune dit à l'écran un fait que le serveur établit : le décor des jours de fête
s'affiche-t-il (#2312), quelle est l'adresse du site (#2058), sert-on la démo
(#1901), l'installation est-elle suspendue en lecture seule (R6 #1882), l'opérateur est-il désigné par l'exploitant (`auth/operateur`,
31/10/2026), quel contrat d'API l'installation sert (`app/contrat`, #2456 : l'app
iOS adapte ses gestes à une installation plus ancienne), et quelle release elle sert
(`installation.version_logicielle`, #2833 : une app juge « au moins vX.Y.Z »), et la
version minimale de chaque app (`contrat/versions_minimales`, #2994), et si la
copropriété a réécrit le sous-titre de la connexion (`utils/sous_titre_connexion`, #3354). Sorties de
`routers/config.py` pour qu'il reste sous 500 lignes : une clé calculée neuve
s'ajoute ici, et `PUT /config` la refuse (`utils/reglages`).
"""

from __future__ import annotations

from app import contrat
from app.contrat import circulation, versions_minimales
from app.auth import operateur
from app.inscription import regime, suspension
from app.utils import demo, installation, sous_titre_connexion
from app.utils.liens import adresse_du_site
from app.utils.services import (
    CLE_PUBLIQUE_DECOR_FETES,
    SERVICE_DECOR_FETES,
    cle_actif,
    service_actif,
)


def _drapeau(vrai: bool) -> str:
    return "1" if vrai else "0"


#: Les réglages que `cles_calculees` lit : `GET /config` ne lit qu'eux en plus de sa liste
#: blanche (#3436). 🔒 `test_config_site_lue_par_cles.py` compare sa réponse à celle
#: d'une lecture de la table entière.
CLES_LUES = frozenset({cle_actif(SERVICE_DECOR_FETES), sous_titre_connexion.CLE})


def cles_calculees(reglages: dict[str, str]) -> dict[str, str]:
    """Les clés calculées, d'après les réglages lus en base (`ConfigSite`)."""
    return {
        #  La clé d'activation du décor ne sort pas : sa lecture unique, oui.
        CLE_PUBLIQUE_DECOR_FETES: _drapeau(service_actif(reglages, SERVICE_DECOR_FETES)),
        "site_url": adresse_du_site(),
        demo.CLE_PUBLIQUE: _drapeau(demo.est_demo()),
        suspension.CLE_PUBLIQUE: _drapeau(regime.est_suspendue()),
        operateur.CLE_PUBLIQUE: _drapeau(operateur.designe_par_l_exploitant()),
        contrat.CLE_PUBLIQUE: contrat.VERSION_CONTRAT,
        "version_logicielle": installation.version_logicielle(),
        **versions_minimales.cles_publiques(circulation.APPS),
        #  Le fait, pas le texte traduit : `GET /config` ne connaît pas la langue du compte.
        sous_titre_connexion.CLE_PUBLIQUE: _drapeau(
            sous_titre_connexion.reecrit(reglages.get(sous_titre_connexion.CLE))
        ),
    }
