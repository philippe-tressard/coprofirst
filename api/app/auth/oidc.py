"""OpenID Connect, réduit à ce que Google et Apple demandent ici (#3775, lot 2).

Un seul protocole pour les deux : la découverte (`/.well-known/openid-configuration`), le
code d'autorisation, l'échange de serveur à serveur, le jeton d'identité vérifié. Ce module
ne connaît ni compte ni session : il rend un SUJET prouvé, ou refuse
(`auth/identites_externes` en fait une connexion, un lien ou une inscription).

## Les règles

- **Désactivé tant que l'installation n'a pas ses identifiants** (`Settings`, dans `.env`) :
  un fournisseur dont un réglage manque n'existe pas. Rien ne part non plus de la démo.
- **Le code seul** (`response_type=code`), échangé avec le secret du client : aucun jeton ne
  passe par le navigateur. Le jeton d'identité n'est accepté que de CET échange — les
  installations partagent les identifiants de l'éditeur, `aud` ne les distingue donc pas.
- **Le `nonce` est exigé des deux** ; PKCE, de celui qui l'annonce à la découverte (Google).
  Apple ne l'annonce pas : lui envoyer un paramètre qu'il ne documente pas serait un pari.
- **`openid email` et rien d'autre** : ni nom, ni photo, ni accès à un service. L'adresse
  ne sert qu'à remplir d'avance le formulaire d'inscription ; elle n'est jamais gardée, et
  jamais lue comme la preuve qu'un compte est le bon.
- **Une adresse de retour par INSTALLATION** (arbitré le 25/12/2026), sur son `ORIGIN` : les
  fournisseurs en plafonnent le nombre, et une installation commune n'en déclare qu'une.
  `routers/identites_retour` renvoie ensuite vers la copropriété.
- **Aucun appel ne tient une connexion à la base** (#3899) : l'appelant valide avant.
"""

from __future__ import annotations

import hmac
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import HTTPException

from app.auth import pkce
from app.config import get_settings
from app.utils.cle_pem import pem_du_reglage
from app.utils.demo import est_demo, exiger_hors_demo
from app.utils.push.apns import EQUIPE
from app.utils.recuperer import present_ou_404

logger = logging.getLogger("hostachy.identites")

GOOGLE = "google"
APPLE = "apple"
CODES = frozenset({GOOGLE, APPLE})
_NOMS = {GOOGLE: "Google", APPLE: "Apple"}


def nom_du_fournisseur(code: str) -> str:
    """Le nom affiché d'un lien, même quand l'installation ne sert plus son fournisseur."""
    return _NOMS.get(code, code)


PORTEE = "openid email"

#: Le chemin public du retour, sous l'`ORIGIN` de l'installation. Il se déclare tel quel
#: chez Google et chez Apple : le changer casse toutes les installations.
CHEMIN_DU_RETOUR = "/api/plateforme/identites/retour"

DELAI_S = 6.0
#: L'écart d'horloge toléré avec le fournisseur, en secondes.
TOLERANCE_S = 60
DUREE_DU_SECRET_APPLE_S = 300

INJOIGNABLE = "Ce service de connexion ne répond pas. Réessayez, ou utilisez votre mot de passe."
INDISPONIBLE = "Ce moyen de connexion n’est pas disponible sur ce site."


#: Ce que lève une réponse absente ou qui n'a pas la forme publiée : le fournisseur est en
#: panne, la personne n'y est pour rien.
REPONSES_ILLISIBLES = (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError)


class IdentiteRefusee(Exception):
    """Le fournisseur a répondu, et sa réponse ne prouve rien. Le motif va au journal, jamais
    à l'écran."""


@dataclass(frozen=True)
class Fournisseur:
    code: str
    nom: str
    #: Les émetteurs admis ; le premier porte la découverte.
    emetteurs: tuple[str, ...]
    client_id: str
    #: Le secret, fabriqué à l'usage : celui d'Apple est un jeton signé de cinq minutes.
    secret: Callable[[], str]
    #: Apple rend l'adresse par un POST de formulaire, et l'exige dès qu'on la demande.
    mode_de_reponse: str = ""


@dataclass(frozen=True)
class Identite:
    """Ce qu'un fournisseur a prouvé."""

    sujet: str
    #: L'adresse qu'il annonce, pour remplir le formulaire — jamais une preuve.
    email: str


def _secret_apple() -> str:
    """Le secret du client Apple : un JWT ES256 signé par la clé `.p8` de l'éditeur."""
    s = get_settings()
    maintenant = int(time.time())
    return jwt.encode(
        {
            "iss": EQUIPE,
            "iat": maintenant,
            "exp": maintenant + DUREE_DU_SECRET_APPLE_S,
            "aud": "https://appleid.apple.com",
            "sub": s.apple_client_id,
        },
        pem_du_reglage(s.apple_cle) or "",
        algorithm="ES256",
        headers={"kid": s.apple_id_cle},
    )


def fournisseurs() -> dict[str, Fournisseur]:
    """Les fournisseurs que CETTE installation sert, dans l'ordre de l'écran — aucun en démo."""
    if est_demo():
        return {}
    s = get_settings()
    servis: dict[str, Fournisseur] = {}
    if s.google_client_id and s.google_client_secret:
        servis[GOOGLE] = Fournisseur(
            GOOGLE,
            "Google",
            ("https://accounts.google.com", "accounts.google.com"),
            s.google_client_id,
            lambda: s.google_client_secret,
        )
    if s.apple_client_id and s.apple_id_cle and pem_du_reglage(s.apple_cle):
        servis[APPLE] = Fournisseur(
            APPLE,
            "Apple",
            ("https://appleid.apple.com",),
            s.apple_client_id,
            _secret_apple,
            "form_post",
        )
    return servis


def fournisseur_servi(code: str) -> Fournisseur:
    """Le fournisseur de ce code — 404 s'il n'est pas servi ici."""
    return present_ou_404(fournisseurs().get(code), INDISPONIBLE)


def adresse_de_retour() -> str:
    """L'unique adresse de retour de l'installation, telle que déclarée chez les fournisseurs."""
    return get_settings().origin.rstrip("/") + CHEMIN_DU_RETOUR


def _lire(client: httpx.Client, url: str) -> dict:
    reponse = client.get(url)
    reponse.raise_for_status()
    return reponse.json()


def _decouvrir(client: httpx.Client, fournisseur: Fournisseur) -> dict:
    """Ce que le fournisseur publie de lui-même — et c'est bien de lui qu'il parle."""
    publie = _lire(client, f"{fournisseur.emetteurs[0]}/.well-known/openid-configuration")
    if publie.get("issuer") not in fournisseur.emetteurs:
        raise IdentiteRefusee("découverte d'un autre émetteur")
    return publie


def _injoignable(fournisseur: Fournisseur, erreur: Exception) -> HTTPException:
    #  Le TYPE seul : le message d'httpx cite l'adresse appelée.
    logger.warning("%s injoignable : %s", fournisseur.code, type(erreur).__name__)
    return HTTPException(502, INJOIGNABLE)


def _motif(rendu: httpx.Response) -> str:
    """Le code d'erreur OAuth (`invalid_client`, `invalid_grant`…) : il distingue un réglage
    faux d'un code échu. Le reste de la réponse, texte étranger, ne va pas au journal."""
    try:
        motif = rendu.json().get("error")
    except (ValueError, AttributeError):
        motif = None
    connu = isinstance(motif, str) and motif.replace("_", "").isalpha() and len(motif) < 40
    return motif if connu else str(rendu.status_code)


def adresse_de_depart(fournisseur: Fournisseur, etat: str, nonce: str, verificateur: str) -> str:
    """L'adresse du fournisseur où envoyer la personne — 502 s'il ne répond pas."""
    exiger_hors_demo(fournisseur.nom)
    try:
        with httpx.Client(timeout=DELAI_S) as client:
            publie = _decouvrir(client, fournisseur)
        base = publie["authorization_endpoint"]
    except (*REPONSES_ILLISIBLES, IdentiteRefusee) as erreur:
        raise _injoignable(fournisseur, erreur) from erreur
    parametres = {
        "client_id": fournisseur.client_id,
        "redirect_uri": adresse_de_retour(),
        "response_type": "code",
        "scope": PORTEE,
        "state": etat,
        "nonce": nonce,
    }
    if fournisseur.mode_de_reponse:
        parametres["response_mode"] = fournisseur.mode_de_reponse
    if "S256" in publie.get("code_challenge_methods_supported", ()):
        parametres["code_challenge"] = pkce.condense(verificateur)
        parametres["code_challenge_method"] = "S256"
    return f"{base}?{urlencode(parametres)}"


def identite_prouvee(
    fournisseur: Fournisseur, code: str, nonce: str, verificateur: str
) -> Identite:
    """Échange le code et vérifie le jeton d'identité rendu. 502 si le fournisseur ne répond
    pas ; `IdentiteRefusee` si sa réponse ne prouve rien."""
    exiger_hors_demo(fournisseur.nom)
    try:
        with httpx.Client(timeout=DELAI_S) as client:
            publie = _decouvrir(client, fournisseur)
            demande = {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": adresse_de_retour(),
                "client_id": fournisseur.client_id,
                "client_secret": fournisseur.secret(),
            }
            if "S256" in publie.get("code_challenge_methods_supported", ()):
                demande["code_verifier"] = verificateur
            rendu = client.post(publie["token_endpoint"], data=demande)
            if 400 <= rendu.status_code < 500:
                raise IdentiteRefusee(f"code refusé ({_motif(rendu)})")
            rendu.raise_for_status()
            jeton = rendu.json().get("id_token")
            cles = _lire(client, publie["jwks_uri"])
    except (*REPONSES_ILLISIBLES, jwt.PyJWTError) as erreur:
        raise _injoignable(fournisseur, erreur) from erreur
    return _verifier(fournisseur, jeton, cles, nonce)


def _verifier(fournisseur: Fournisseur, jeton: object, cles: dict, nonce: str) -> Identite:
    """Signature, émetteur, destinataire, échéance et `nonce` — dans cet ordre ou pas du tout."""
    if not isinstance(jeton, str):
        raise IdentiteRefusee("aucun jeton d'identité")
    try:
        cle = jwt.PyJWKSet.from_dict(cles)[jwt.get_unverified_header(jeton).get("kid", "")]
        charge = jwt.decode(
            jeton,
            cle.key,
            #  Une seule méthode, écrite ici : jamais celle que le jeton annonce.
            algorithms=["RS256"],
            audience=fournisseur.client_id,
            issuer=list(fournisseur.emetteurs),
            leeway=TOLERANCE_S,
            options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"]},
        )
    except (jwt.PyJWTError, KeyError) as erreur:
        raise IdentiteRefusee(f"jeton d'identité : {type(erreur).__name__}") from erreur
    if not hmac.compare_digest(str(charge["nonce"]).encode(), nonce.encode()):
        raise IdentiteRefusee("nonce d'une autre tentative")
    sujet = charge["sub"]
    if not isinstance(sujet, str) or not sujet:
        raise IdentiteRefusee("jeton sans sujet")
    email = charge.get("email")
    return Identite(sujet, email if isinstance(email, str) else "")
