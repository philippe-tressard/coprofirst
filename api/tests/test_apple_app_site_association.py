"""Garde-fou : `/.well-known/apple-app-site-association` ouvre l'app iOS sur les bons liens (#2459).

POURQUOI : l'app iOS s'ouvre depuis un lien de courriel ou le QR de la fiche arrivant
(liens universels d'Apple). Chaque installation doit donc servir ce fichier, en JSON,
sans redirection — ce que tient `test_liens_d_application.py`, avec `assetlinks.json`
d'Android (#2788). Ici, les CHEMINS. Deux défauts guettent, et aucun ne fait d'erreur :

  * un chemin que NOS courriels ouvrent et que le fichier ne couvre pas — le lien
    s'ouvre dans Safari, l'app n'est jamais proposée ;
  * un chemin couvert que l'app ne sait pas afficher — elle s'ouvre sur un écran
    qui n'existe pas.

Le premier se mesure : les chemins sont LUS dans les modèles de courriel et dans les
deux liens à jeton de l'API, jamais devinés. Le second est une décision : les chemins que
l'app n'ouvre pas encore sont DÉCLARÉS ci-dessous, avec leur raison, et le test échoue
quand l'un d'eux cesse d'être écrit ailleurs (une exception qui ne sert plus se retire).

Ne sont pas lus ici : les liens bâtis à l'exécution (`{{ objet.lien }}`, `{{ lien }}`),
dont la forme est `/tickets/<id>` ou un chemin de menu ; `/tickets/*` les couvre.

Le test lit `front/` depuis `api/tests/` comme `test_security_txt.py` : la CI n'exécute
pytest qu'ici, et un contrôle sans exécution est un contrôle absent.
"""

import json
import pathlib
import re
from tests.aides_sources import modules_app

_RACINE = pathlib.Path(__file__).resolve().parents[2]
_FICHIER = _RACINE / "front" / "static" / ".well-known" / "apple-app-site-association"

#: Identifiant d'équipe Apple (public : il figure dans chaque app signée) et
#: identifiant d'app (`PRODUCT_BUNDLE_IDENTIFIER` de coprofirst-ios/project.yml).
APP_ID = "GUX8KASNTG.fr.coprofirst.app"

#: Où un chemin de lien se lit : les modèles de courriel, et les deux liens à jeton.
_SOURCES_COURRIELS = [m.chemin for m in modules_app("seed/emails", minimum=3, recursif=False)]
_SOURCES_JETONS = [
    _RACINE / "api" / "app" / "utils" / "verification_adresse.py",
    _RACINE / "api" / "app" / "routers" / "auth_mot_de_passe.py",
]

#: Chemins que nos courriels ouvrent et que l'app n'ouvre PAS (v1) : le lien reste
#: dans le navigateur. Une entrée ne vit que tant qu'un courriel écrit encore ce chemin.
NON_OUVERTS_PAR_L_APP = {
    "/admin": "l'administration est le dernier lot de l'app (#2460)",
    "/calendrier": "pas d'écran Calendrier dans l'app v1",
    "/auth/moyens-d-entree": "la revue des passkeys et des comptes liés, dans le navigateur",
    "/point-cs/x": "validation d'une synthèse par jeton, dans le navigateur",
    "/delegations": "l'app n'ouvre cet écran qu'au conseil et aux aidants, et le courriel part à "
    "la personne aidée",
    "/mon-lot": "la liste de ses badges se confirme, et une demande se suit, sur le site seul "
    "(coprofirst-ios#908)",
}

#: Un `{{ app.url }}` suivi d'un chemin littéral. Un chemin qui finit par « / » est
#: suivi d'un identifiant : on lui en pose un pour l'essai (`/tickets/x`).
_CHEMIN_COURRIEL = re.compile(r"\{\{ app\.url \}\}(?=[\"/?])((?:/[a-z0-9\-]+)*/?)")
_CHEMIN_JETON = re.compile(r"\{site_url\}((?:/[a-z0-9\-]+)+)")


def _document() -> dict:
    return json.loads(_FICHIER.read_text(encoding="utf-8"))


def _composants() -> list[dict]:
    (detail,) = _document()["applinks"]["details"]
    return detail["components"]


def _correspond(motif: str, chemin: str) -> bool:
    """Le jeu de caractères d'Apple : `*` = zéro ou plusieurs caractères, `?` = un seul."""
    expr = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in motif)
    return re.fullmatch(expr, chemin) is not None


def _couvert(chemin: str) -> bool:
    return any(
        _correspond(c["/"], chemin) for c in _composants() if "/" in c and "exclude" not in c
    )


def _chemins_lus() -> set[str]:
    trouves: set[str] = set()
    for fichier in _SOURCES_COURRIELS:
        for brut in _CHEMIN_COURRIEL.findall(fichier.read_text(encoding="utf-8")):
            trouves.add("/" if brut == "" else brut + "x" if brut.endswith("/") else brut)
    for fichier in _SOURCES_JETONS:
        trouves.update(_CHEMIN_JETON.findall(fichier.read_text(encoding="utf-8")))
    return trouves


def test_cas_zero_les_chemins_sont_bien_lus():
    """Une lecture qui ne trouve rien ne prouve rien : les chemins connus doivent sortir."""
    lus = _chemins_lus()
    assert {"/", "/tickets/x", "/auth/connexion", "/auth/verifier-email"} <= lus, sorted(lus)
    assert "/auth/reinitialisation-mdp" in lus, sorted(lus)


def test_l_app_est_celle_de_l_equipe_apple_du_projet():
    (detail,) = _document()["applinks"]["details"]
    assert detail["appIDs"] == [APP_ID]


def test_chaque_chemin_de_courriel_est_couvert_ou_declare_non_ouvert():
    manquants = sorted(
        c for c in _chemins_lus() if not _couvert(c) and c not in NON_OUVERTS_PAR_L_APP
    )
    assert not manquants, (
        f"chemins de courriel hors du fichier : {manquants}. Les couvrir dans "
        "front/static/.well-known/apple-app-site-association, ou les déclarer dans "
        "NON_OUVERTS_PAR_L_APP avec leur raison."
    )


def test_un_chemin_declare_non_ouvert_n_est_pas_couvert_et_sert_encore():
    lus = _chemins_lus()
    for chemin, raison in NON_OUVERTS_PAR_L_APP.items():
        assert chemin in lus, f"{chemin} n'est plus écrit dans un courriel : retirer l'exception"
        assert not _couvert(chemin), f"{chemin} est couvert : retirer l'exception ({raison})"


def test_la_racine_est_couverte_seule_pour_le_qr_de_la_fiche_arrivant():
    """Le QR encode l'adresse du site : `/` ouvre l'app, `/mentions-legales` reste web."""
    assert _couvert("/")
    assert not _couvert("/mentions-legales")
    assert not _couvert("/politique-de-confidentialite")


def test_l_app_ios_recoit_les_passkeys_du_site():
    """Sans `webcredentials`, iOS refuse à l'app la passkey du site : l'administrateur,
    à qui elle est obligatoire depuis #3775, n'entre plus dans l'app (#3904)."""
    assert _document()["webcredentials"]["apps"] == [APP_ID]
