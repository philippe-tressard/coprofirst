"""Ce qui part de l'installation vers le relais, et ce que le relais envoie à Apple (#2493).

Spécification : `specs/architecture/notifications-push.md` §3 (N4, N5) et §5.

## Un schéma FERMÉ

`Envoi` refuse tout champ inconnu : la minimisation se contrôle par le contrat,
pas par la bonne foi (N5). Il ne porte que l'appareil (jeton, environnement),
l'abonnement opaque, le NIVEAU — `urgent` pour les seuls avis urgents, décision
du 03/11/2026 —, l'horodatage et un nonce. Ni titre, ni type, ni nom, ni
identifiant d'utilisateur ou de notification : 🔒 `test_push_porte.py`.

## La charge FCM (#2789)

`charge_fcm` est son pendant pour Android : Firebase Cloud Messaging HTTP v1,
l'abonnement, la priorité haute pour un avis urgent seulement — et aucun texte : un
message de données, dont l'app compose la bannière (#3506).

## La langue de la bannière (#3320)

Le texte reste fixe et français ; chez Apple il porte en plus une CLÉ que l'app traduit
dans la langue de l'appareil — `loc-key`, la phrase elle-même (clé française) : une app
qui ne la connaît pas l'affiche telle quelle. N5 est inchangé, et le schéma `Envoi`
aussi — la charge se compose au relais. Chez Google, aucun texte ne part (#3506) : le
SDK Firebase afficherait le `body` d'un bloc `notification` sans lire `body_loc_key`
(`NotificationParams.getPossiblyLocalizedString`) ; l'app Android compose donc la
bannière elle-même, à partir d'un message de données.

## La charge APNs

`mutable-content` (#4053) laisse l'extension de l'app remplacer ce texte sur le téléphone,
par ce qu'elle lit auprès de l'installation (`GET /appareils/avertissement`) : rien de plus
ne part chez Apple. Une app sans extension l'ignore.

`charge_apns` est la seule écriture de ce qui part chez Apple — le transport APNs du
relais la compose par elle (`utils/push/apns`, #2494), jamais l'installation (N4). Un texte générique fixe,
l'abonnement, le niveau *time-sensitive* pour un avis urgent, et **aucune
pastille** (décision du 03/11/2026 : l'application la calcule à l'ouverture).
"""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Literal

import re

from pydantic import ConfigDict, Field, model_validator
from app.schemas_communs import CorpsRecu

from app.utils import horloge

#: Un jeton APNs : 32 octets en hexadécimal aujourd'hui ; Apple se réserve de l'allonger.
MOTIF_JETON = r"^[0-9a-fA-F]{64,200}$"
#: Un jeton d'enregistrement FCM (#2789) : base64 URL et « : », ~150 à 250 caractères ;
#: Google n'en garantit pas la longueur, la borne haute est large.
MOTIF_JETON_FCM = r"^[A-Za-z0-9_:-]{100,1024}$"
#: Le motif du jeton, par plateforme — une table, lue par l'envoi ET par la route.
MOTIFS_JETON = {"apns": MOTIF_JETON, "fcm": MOTIF_JETON_FCM}
#: L'abonnement tiré par l'application : aléatoire, sans signification hors du téléphone.
MOTIF_ABONNEMENT = r"^[A-Za-z0-9_-]{16,64}$"

Environnement = Literal["production", "developpement"]
Plateforme = Literal["apns", "fcm"]
Niveau = Literal["normal", "urgent"]

#: Le texte de la bannière — fixe, en français, jamais un réglage d'une installation (§5).
TITRE = "CoproFirst"
CORPS = "Vous avez une nouvelle notification."


def jeton_conforme(plateforme: str, jeton: str) -> bool:
    """PURE. Le jeton a-t-il la forme de celui de sa plateforme ?"""
    motif = MOTIFS_JETON.get(plateforme)
    return bool(motif and re.fullmatch(motif, jeton or ""))


class JetonDePlateforme(CorpsRecu):
    """Un jeton et sa plateforme, jugés ensemble — la base de l'envoi ET de la route
    `POST /appareils` (#2789) : le motif du jeton dépend de la plateforme."""

    #: `apns` par défaut : l'app iOS publiée avant #2789 ne l'envoie pas.
    plateforme: Plateforme = "apns"
    jeton: str = Field(max_length=1024)

    @model_validator(mode="after")
    def _jeton_de_sa_plateforme(self):
        if not jeton_conforme(self.plateforme, self.jeton):
            raise ValueError(f"jeton non conforme au motif de {self.plateforme}")
        return self


class Envoi(JetonDePlateforme):
    """La demande d'avertir UN appareil — rien de plus ne sort de l'installation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    environnement: Environnement
    abonnement: str = Field(pattern=MOTIF_ABONNEMENT)
    niveau: Niveau
    emis_le: datetime
    nonce: str


def envoi_pour(appareil, *, urgent: bool) -> Envoi:
    """L'envoi qui avertit `appareil` — horodaté et à usage unique (§4, point 5)."""
    return Envoi(
        plateforme=appareil.plateforme,
        jeton=appareil.jeton,
        environnement=appareil.environnement,
        abonnement=appareil.abonnement,
        niveau="urgent" if urgent else "normal",
        emis_le=horloge.maintenant(),
        nonce=secrets.token_urlsafe(16),
    )


def alerte_apns() -> dict:
    """PURE. La bannière APNs (#3320) : l'app iOS traduit `loc-key` par son catalogue, aux
    clés françaises (`standards/11` §8) — la clé EST la phrase, qu'iOS affiche telle quelle
    quand le catalogue ne la connaît pas : une app d'avant montre la bannière française."""
    return {"title": TITRE, "body": CORPS, "loc-key": CORPS}


def charge_apns(envoi: Envoi) -> dict:
    """PURE. Le corps envoyé à APNs : texte fixe, abonnement, niveau — aucune pastille."""
    aps: dict = {"alert": alerte_apns(), "sound": "default", "mutable-content": 1}
    if envoi.niveau == "urgent":
        #  Traverse le mode Concentration : réservé aux avis urgents (décision du 03/11/2026).
        aps["interruption-level"] = "time-sensitive"
    return {"aps": aps, "a": envoi.abonnement}


def charge_fcm(envoi: Envoi) -> dict:
    """PURE. Le message envoyé à FCM HTTP v1 (#2789) : l'abonnement seul, la bannière
    regroupée par abonnement, la priorité haute pour un avis urgent seulement. Ni résidence,
    ni titre, ni type, ni nombre — ni texte : un message de DONNÉES (#3506), dont l'app
    Android compose la bannière dans la langue de l'appareil ; un bloc `notification`
    ferait afficher par le SDK Firebase son `body` français (§5)."""
    return {
        "message": {
            "token": envoi.jeton,
            "data": {"a": envoi.abonnement},
            "android": {
                "collapse_key": envoi.abonnement,
                "priority": "high" if envoi.niveau == "urgent" else "normal",
            },
        }
    }


def entetes_apns(envoi: Envoi) -> dict[str, str]:
    """PURE. Les en-têtes APNs propres à l'envoi : une bannière par abonnement (§5)."""
    return {"apns-push-type": "alert", "apns-collapse-id": envoi.abonnement}


__all__ = [
    "CORPS",
    "Envoi",
    "JetonDePlateforme",
    "MOTIF_ABONNEMENT",
    "MOTIF_JETON",
    "MOTIF_JETON_FCM",
    "MOTIFS_JETON",
    "TITRE",
    "alerte_apns",
    "charge_apns",
    "charge_fcm",
    "jeton_conforme",
    "entetes_apns",
    "envoi_pour",
]
