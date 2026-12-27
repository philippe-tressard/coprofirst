"""Les routeurs du préfixe `/auth`, montés ensemble (#3775).

`routers/auth.py` s'est découpé par notion au fil de l'eau — mot de passe, profil,
télémétrie, passkeys, Google et Apple, connexion de l'app — sans changer une URL : chaque module porte le même préfixe, et
FastAPI additionne les routeurs. Leur montage tenait en cinq lignes de `main.py`, une par
découpe ; il vit ici, et un module de plus sous `/auth` s'ajoute à `ROUTEURS`.

`auth_suppression` n'y est pas : la suppression de compte se monte avec les routeurs sans
particularité de `main.py`, plus loin dans l'ordre.
"""

from fastapi import FastAPI

from app.routers import (
    auth,
    auth_app,
    auth_arrivee,
    auth_identites,
    auth_mot_de_passe,
    auth_moyens,
    auth_passkeys,
    auth_profil,
    auth_telemetrie,
    identites_retour,
)

#: Dans l'ordre du montage. `auth_telemetrie` : les trois routes RGPD sur la mesure
#: d'audience, qui ne parlent pas d'authentification mais d'une donnée que le site collecte.
#: `identites_retour` : l'adresse où Google et Apple rendent la personne, sous `/plateforme`.
ROUTEURS = (
    auth,
    auth_mot_de_passe,
    auth_moyens,
    auth_passkeys,
    auth_identites,
    identites_retour,
    auth_app,
    auth_profil,
    auth_arrivee,
    auth_telemetrie,
)


def installer(app: FastAPI) -> None:
    """Monte chaque routeur de `ROUTEURS` sur l'application."""
    for module in ROUTEURS:
        app.include_router(module.router)
