"""Les gardes communes à tout envoi d'une installation — écrites ICI, appelées ailleurs (#2953).

Quatre points reçoivent un envoi signé : l'inscription et le bail (`routeur._lire_signee`),
le rapport nocturne (`routeur.recevoir_rapport`), la notification relayée
(`relais.relayer`) et le signalement relayé (`relais_signalements.relayer`, #3734).
Chacun appelle, dans l'ordre que sa spécification fixe :

1. `lire_contrat` — taille (413), contrat de données (422), version du contrat (400) ;
2. ses gardes propres — le relais croit le bail AVANT la signature, le rapport retrouve
   l'installation dont il vérifie la clé ENREGISTRÉE ;
3. `exiger_signature` — la signature de la clé, sur les octets REÇUS (401).

Les deux RELAIS partagent en plus trois gardes, écrites ici et paramétrées par leur
service : `bail_admis` (le bail se croit ; il rend les services accordés),
`sous_le_plafond` (le débit d'UNE installation) et `frais_et_unique` (un envoi rejoué ne
passe pas deux fois). Leur état de processus vit ici, une table par service.

Le refus dit quelle garde a manqué, jamais ce qu'il a lu.
🔒 `tests/test_signature_registre_source_unique.py` : `signature.verifier` n'a que ses
appelants déclarés, et chaque route du registre atteint `exiger_signature`.
"""

from __future__ import annotations

import logging
from collections import deque
from datetime import datetime, timedelta

from fastapi import HTTPException, Request
from pydantic import ValidationError

from app.inscription import cles, constat
from app.inscription.depot import EtatLocal
from app.registre import signature
from app.registre.contrat import EN_TETE_SIGNATURE, VERSION_CONTRAT

logger = logging.getLogger("hostachy.registre")

#: Une demande d'inscription pèse moins d'un kilo-octet ; au-delà de 16, ce n'en est pas une.
TAILLE_MAX = 16 * 1024

#: Ce que reçoit le point, et ses deux refus : les messages servis restent ceux d'avant.
_REFUS = {
    "demande": (
        "Demande trop volumineuse.",
        "Demande illisible : elle ne suit pas le contrat de données.",
    ),
    "rapport": (
        "Rapport trop volumineux.",
        "Rapport illisible : il ne suit pas le contrat de données.",
    ),
}


def lire_contrat(corps: bytes, schema, objet: str = "demande", taille_max: int = TAILLE_MAX):
    """L'envoi que portent les octets reçus, au contrat et à sa version — ou 413, 422, 400.

    `taille_max` : un signalement relayé porte le texte d'un dossier (`relais_signalements`).
    """
    trop_gros, illisible = _REFUS[objet]
    if len(corps) > taille_max:
        raise HTTPException(413, trop_gros)
    try:
        envoi = schema.model_validate_json(corps)
    except ValidationError:
        raise HTTPException(422, illisible) from None
    if envoi.version_contrat != VERSION_CONTRAT:
        raise HTTPException(400, f"Version du contrat de données attendue : {VERSION_CONTRAT}.")
    return envoi


def exiger_signature(cle_publique: str, corps: bytes, request: Request) -> None:
    """401 si les octets reçus ne sont pas signés par `cle_publique`.

    `signature.verifier` rend `False` pour une clé mal formée : la vérifier à part
    n'ajoutait rien au refus (la fonction qui le faisait est retirée, #3434).
    """
    if not signature.verifier(cle_publique, corps, request.headers.get(EN_TETE_SIGNATURE, "")):
        raise HTTPException(401, "Signature de l'installation absente ou invalide.")


def registre_indisponible(session, exc: Exception, quoi: str):
    """La base du registre a échoué : annuler, le journaliser sans rien de reçu, rendre 503.

    Écrit une fois pour chaque point qui écrit au registre (`routeur`, les relais)."""
    session.rollback()
    logger.warning("registre : %s (%s)", quoi, type(exc).__name__)
    return HTTPException(503, "Le registre est indisponible.")


#: L'état de PROCESSUS des deux relais, par service puis par installation (gardes 2 et 5) :
#: les instants de ses derniers envois, et les nonces vus dans la fenêtre. Aucune donnée
#: de copropriété ; perdu au redémarrage, ce qui ne rouvre qu'une fenêtre de cinq minutes.
_envois: dict[str, dict] = {}
_nonces: dict[str, dict[str, datetime]] = {}


def bail_admis(demande, maintenant: datetime) -> frozenset[str]:
    """Le bail joint se croit et l'installation est active — 403 sinon. Rend ses services.

    `demande` porte `identifiant`, `bail` et `cle_publique` : la règle est celle de
    l'installation elle-même (`inscription/constat.constater`), sans rien en recopier.
    Chaque relais dit lui-même, par sa phrase, le service que le bail n'accorde pas.
    """
    verdict = constat.constater(
        EtatLocal(identifiant=demande.identifiant, bail=demande.bail.model_dump(mode="json")),
        maintenant=maintenant,
        cle_installation=demande.cle_publique,
        reference=False,
        essai=False,
        cles=cles.CLES_REFERENCE,
        revoquees=cles.REVOQUEES,
    )
    if verdict.etat != constat.ACTIVE:
        raise HTTPException(403, f"Bail non admis : {verdict.raison}.")
    return frozenset(verdict.services or ())


def sous_le_plafond(service: str, identifiant: str, maintenant: datetime, plafond: int) -> None:
    """Au plus `plafond` envois d'UNE installation sur une minute glissante — 429 au-delà."""
    passes = _envois.setdefault(service, {}).setdefault(identifiant, deque())
    while passes and maintenant - passes[0] > timedelta(minutes=1):
        passes.popleft()
    if len(passes) >= plafond:
        raise HTTPException(429, "Trop d'envois de cette installation : réessayer plus tard.")
    passes.append(maintenant)


def frais_et_unique(
    service: str, emis_le: datetime, nonce: str, maintenant: datetime, fenetre: timedelta
) -> None:
    """L'envoi date de moins de `fenetre`, et son nonce n'a jamais servi — 400, 409."""
    vus = _nonces.setdefault(service, {})
    for vu, vu_le in list(vus.items()):
        if maintenant - vu_le > fenetre:
            vus.pop(vu, None)
    if abs(maintenant - emis_le) > fenetre:
        raise HTTPException(400, "Envoi hors de la fenêtre de fraîcheur.")
    if nonce in vus:
        raise HTTPException(409, "Envoi déjà reçu.")
    vus[nonce] = maintenant
