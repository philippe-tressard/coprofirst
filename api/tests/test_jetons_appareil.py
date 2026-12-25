"""Un jeton d'appareil n'ouvre QUE les routes de sa portée — toutes les routes, chaque portée.

Le mécanisme est un (#2770, #2771) : `auth/jetons_appareil.PORTEES` dit, portée par
portée, les routes qu'un appareil appairé — montre, écran de hall — peut lire. Ce
fichier tient la table de trois façons :

1. **Le balayage** : pour CHAQUE portée, un vrai jeton est émis par son vrai parcours
   (le téléphone connecté pour la montre, l'appairage RFC 8628 pour l'écran et la TV), puis
   CHAQUE opération montée de l'application est appelée avec lui seul. Hors de la table,
   le jeton ne doit rien changer à ce qu'un anonyme obtient : refusé là où l'anonyme est
   refusé, rien de plus là où la route est publique. Dans la table, il doit passer.
2. **Le défaut fermé** : portée inconnue, méthode ou chemin absents, segment de trop.
3. **Les deux sens du câblage** : toute route qui lit un jeton d'appareil est dans la
   table, et toute route de la table en lit un.

Une portée neuve sans son émission ici fait échouer `test_chaque_portee_est_balayee`.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth import deps
from app.auth.jetons_appareil import PORTEES, route_ouverte
from app.main import app
from tests.aides_appareils import jeton_d_avertissement, jeton_de_montre, jeton_de_tv
from tests.aides_sources import chemin_concret, operations_montees, resout
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`

#: Le cas zéro du balayage — un ordre de grandeur, pas une valeur figée.
MINIMUM_OPERATIONS = 300
#: Ce qui dit « refusé » au porteur d'un jeton.
REFUS = (401, 403)


#: L'émission réelle de chaque portée.
EMISSIONS = {
    "avertissement": jeton_d_avertissement,
    "montre": jeton_de_montre,
    "tv": jeton_de_tv,
}


def _operations() -> list[tuple[str, str]]:
    return sorted({(m, c) for m, c, _r in operations_montees(app) if m != "HEAD"})


def test_chaque_portee_est_balayee():
    assert set(EMISSIONS) == set(PORTEES), (
        "une portée sans émission ici n'est pas balayée : ajouter son parcours à EMISSIONS"
    )


@pytest.mark.parametrize("portee", sorted(PORTEES))
def test_un_jeton_d_appareil_n_ouvre_que_les_routes_de_sa_portee(moteur, portee):
    brut = EMISSIONS[portee](moteur)
    appareil = TestClient(app, headers={"Authorization": f"Bearer {brut}"})
    anonyme = TestClient(app)
    operations = _operations()
    assert len(operations) > MINIMUM_OPERATIONS, f"{len(operations)} opérations — cas zéro"
    ouvertes, ecarts = set(), []
    for methode, gabarit in operations:
        chemin = chemin_concret(gabarit)
        avec = appareil.request(methode, chemin)
        #  Le GABARIT de la table, pas le chemin : `/sondages/gestes` répond au gabarit
        #  `/sondages/{sondage_id}` mais c'est une autre route, qui ne lit pas le jeton —
        #  elle doit le refuser comme un anonyme (#3182).
        if (methode, gabarit) in PORTEES[portee].routes:
            ouvertes.add((methode, gabarit))
            if avec.status_code in REFUS:
                ecarts.append(f"{methode} {gabarit} : {avec.status_code} DANS la portée")
            continue
        if avec.status_code in REFUS:
            continue
        sans = anonyme.request(methode, chemin)
        if avec.status_code != sans.status_code:
            ecarts.append(
                f"{methode} {gabarit} : {avec.status_code} avec le jeton, {sans.status_code} sans"
            )
    assert not ecarts, f"portée « {portee} » :\n" + "\n".join(ecarts)
    #  Chaque route de la table a bien été rencontrée, et ouverte : la table ne cite rien de mort.
    assert ouvertes == set(PORTEES[portee].routes), ouvertes


def test_une_route_d_ecriture_refuse_le_jeton_d_appareil(moteur):
    montre = TestClient(app, headers={"Authorization": f"Bearer {jeton_de_montre(moteur)}"})
    tv = TestClient(app, headers={"Authorization": f"Bearer {jeton_de_tv(moteur)}"})
    telephone = TestClient(
        app, headers={"Authorization": f"Bearer {jeton_d_avertissement(moteur)}"}
    )
    #  La bannière d'un téléphone (#4053) : la dernière alerte, jamais la cloche.
    assert telephone.get("/notifications").status_code == 403
    for appareil in (montre, tv, telephone):
        assert appareil.delete("/ecrans/1").status_code in REFUS
        assert appareil.post("/annonces-hall", json={}).status_code in REFUS
        assert appareil.post("/notifications/tout-marquer-lu").status_code in REFUS
        assert appareil.post("/montres", json={"plateforme": "watchos"}).status_code in REFUS
    #  Une portée ne lit pas les routes de l'autre.
    assert montre.get("/flux").status_code == 403
    #  La TV lit le compte, sans un geste : ni voter, ni répondre, ni marquer comme lu, ni
    #  appairer une autre TV, ni lire le profil.
    for methode, chemin in (
        ("POST", "/sondages/1/voter"),
        ("POST", "/idees/1/voter"),
        ("POST", "/annonces/1/reponses"),
        ("PATCH", "/notifications/1/lue"),
        ("POST", "/televisions"),
        ("GET", "/televisions"),
        ("GET", "/auth/me"),
    ):
        assert tv.request(methode, chemin).status_code in REFUS, (methode, chemin)


def test_la_table_est_fermee_par_defaut():
    assert route_ouverte("tv", "GET", "/sondages/3")
    assert route_ouverte("montre", "GET", "/notifications")
    assert route_ouverte("avertissement", "GET", "/appareils/avertissement")
    assert route_ouverte("tv", "GET", "/notifications")
    assert route_ouverte("tv", "GET", "/uploads/tickets/a.jpg")
    assert route_ouverte("tv", "GET", "/uploads/prive/2026/a.pdf")
    assert route_ouverte("tv", "POST", "/telemetry/collect")
    assert route_ouverte("montre", "POST", "/telemetry/collect")
    refusees = [
        ("inconnue", "GET", "/notifications"),
        ("avertissement", "GET", "/notifications"),
        ("avertissement", "POST", "/appareils"),
        ("avertissement", "POST", "/telemetry/collect"),
        ("avertissement", "GET", "/auth/me"),
        ("montre", "GET", "/appareils/avertissement"),
        ("tv", "GET", "/appareils/avertissement"),
        ("", "GET", "/notifications"),
        #  L'écran de hall, coupé (#3183) : sa portée n'existe plus.
        ("ecran", "GET", "/ecrans/moi/affiches"),
        ("tv", "HEAD", "/flux"),
        ("tv", "GET", "/flux/"),
        ("tv", "GET", "/sondages/3/autre"),
        ("tv", "GET", "/ecrans"),
        ("montre", "GET", "/notifications/1"),
        ("montre", "PATCH", "/notifications"),
        ("montre", "GET", "/auth/me"),
        ("montre", "GET", "/flux"),
        ("tv", "GET", "/auth/me"),
        ("tv", "POST", "/flux"),
        ("tv", "GET", "/sondages/1/resultats"),
        ("tv", "GET", "/uploads/"),
        ("tv", "GET", "/uploads/../.env"),
        ("tv", "GET", "/uploads/tickets/../../.env"),
        ("tv", "GET", "/uploads/./tickets/a.jpg"),
        ("tv", "GET", "/uploads//a.jpg"),
        ("tv", "GET", "/ecrans/moi/fil"),
        #  La mesure d'audience : la TV et la montre d'un compte, jamais l'écran de hall (#3195).
        ("ecran", "POST", "/telemetry/collect"),
        ("tv", "GET", "/telemetry/collect"),
        ("montre", "POST", "/telemetry/dashboard"),
    ]
    for portee, methode, chemin in refusees:
        assert not route_ouverte(portee, methode, chemin), (portee, methode, chemin)


def _lit_un_jeton_d_appareil(dependant) -> bool:
    return resout(
        dependant,
        (deps.lecteur_du_compte, deps.utilisateur_ou_anonyme, deps._JETON_APPAREIL),
    )


def test_les_deux_sens_du_cablage():
    """Une route qui lit un jeton d'appareil est dans la table ; une route de la table en lit un."""
    lectrices = {
        (m, c)
        for m, c, r in operations_montees(app)
        if m != "HEAD" and _lit_un_jeton_d_appareil(r.dependant)
    }
    assert lectrices, "aucune route ne lit de jeton d'appareil — cas zéro, la lecture a échoué"
    table = {route for p in PORTEES.values() for route in p.routes}
    assert lectrices == table, (
        f"hors table : {lectrices - table} ; sans lecteur : {table - lectrices}"
    )


def test_la_porte_relit_la_table_meme_sur_une_route_qui_prend_la_dependance(moteur):
    """Défense en profondeur : une route qui prendrait `lecteur_du_compte` HORS de la table
    — un câblage que le test précédent refuse — est refusée quand même au jeton, à la
    requête : la porte relit la table sur le chemin DEMANDÉ, pas sur celui que déclare un
    sous-routeur."""
    from fastapi import APIRouter, Depends, FastAPI

    from app.database import get_session

    essai = FastAPI()
    routeur = APIRouter(prefix="/sondages")
    sous = APIRouter(prefix="/{sondage_id}")

    @sous.get("/hors-table")
    def hors_table(_=Depends(deps.lecteur_du_compte)):
        return {"ouvert": True}

    @sous.post("/ecrire")
    def ecriture(_=Depends(deps.lecteur_du_compte)):
        return {"ouvert": True}

    @sous.get("/lire")
    def lecture_hors_table(_=Depends(deps.lecteur_du_compte)):
        return {"ouvert": True}

    routeur.include_router(sous)
    essai.include_router(routeur)
    essai.dependency_overrides[get_session] = app.dependency_overrides[get_session]
    http = TestClient(essai, headers={"Authorization": f"Bearer {jeton_de_tv(moteur)}"})
    assert http.get("/sondages/3/hors-table").status_code == 403
    assert http.post("/sondages/3/ecrire").status_code == 403
    assert http.get("/sondages/3/lire").status_code == 403
    #  La même dépendance, sur un chemin que la table ouvre : elle passe.
    essai.get("/sondages/{sondage_id}")(lambda _=Depends(deps.lecteur_du_compte): {"ouvert": True})
    assert http.get("/sondages/3").json() == {"ouvert": True}
