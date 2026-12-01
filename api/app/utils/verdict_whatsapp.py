"""Le VERDICT sur l'état du bridge WhatsApp : coupure ordinaire, ou blocage possible (#1061).

## Pourquoi un verdict distinct

Le bridge repose sur Baileys, qui parle WhatsApp Web sans être un client
officiel. Deux pannes se ressemblent à l'écran — « déconnecté » — et n'ont rien
en commun :

- la **coupure ordinaire** : le bridge boucle toutes les ~4 h 45 (`Connection
  closed 428`), se reconnecte seul en quelques minutes. Rien à faire ;
- le **compte déconnecté d'office** : WhatsApp ferme la session (401) ou la
  refuse (403). C'est le signe d'un appairage perdu — ou d'un numéro BLOQUÉ.
  Un redémarrage n'y change rien, et la conduite à tenir n'est pas la même
  (`.claude/skills/infra-rpi`, « Blocage du compte WhatsApp »).

Un troisième cas ne relève ni de l'un ni de l'autre : le **405**. WhatsApp refuse
la VERSION que le client annonce, avant toute authentification — le compte n'y
est pour rien, et un QR rescanné non plus (01/12/2026, #3230 : la version venait
d'un fichier de Baileys resté périmé). Le correctif est dans le bridge
(`whatsapp-bridge/version.js`), pas dans Admin → WhatsApp.

Une déconnexion qui DURE au-delà de quelques heures relève du second cas tant
qu'on ne sait pas mieux : la boucle ordinaire ne dure jamais aussi longtemps.

PURE : l'état, la durée et le code viennent de l'appelant (`/status` du bridge).
La durée est celle de la panne, pas celle du processus : le bridge garde son
horodatage dans `auth_state`, à travers les recréations (`hors_ligne.js`, #3242).
"""

from __future__ import annotations

#: Au-delà, une déconnexion n'est plus la boucle ordinaire (qui dure des minutes).
SEUIL_DURABLE_H = 6

#: Les codes par lesquels WhatsApp ferme lui-même la session (Baileys
#: `DisconnectReason.loggedOut` = 401, `forbidden` = 403).
CODES_COMPTE_FERME = frozenset({401, 403})

#: WhatsApp refuse la version du client annoncée par le bridge (#3230).
CODE_VERSION_REFUSEE = 405

CONDUITE = (
    "Conduite à tenir : ne pas ré-appairer en boucle ; vérifier le téléphone du "
    "numéro appairé ; prévenir les résidents par courriel (le canal de repli) — "
    "voir .claude/skills/infra-rpi, « Blocage du compte WhatsApp »."
)


def verdict_whatsapp(etat: str, hors_ligne_h: float | None, dernier_code: int | None) -> str | None:
    """Le problème à signaler, ou `None` si le bridge est connecté."""
    if etat == "open":
        return None
    if dernier_code in CODES_COMPTE_FERME:
        return (
            f"WhatsApp a fermé la session du bridge (code {dernier_code}) : appairage perdu "
            f"ou numéro BLOQUÉ. Un redémarrage n'y changera rien. {CONDUITE}"
        )
    if dernier_code == CODE_VERSION_REFUSEE:
        return (
            "WhatsApp refuse la version annoncée par le bridge (code 405) : ni le compte ni "
            "l'appairage ne sont en cause, ne pas ré-appairer. Le journal du bridge dit la "
            "version et sa source (« Version WhatsApp annoncée ») ; le correctif est dans "
            "whatsapp-bridge/version.js."
        )
    if hors_ligne_h is not None and hors_ligne_h >= SEUIL_DURABLE_H:
        return (
            f"Bridge WhatsApp hors ligne depuis {int(hors_ligne_h)} h (état : {etat}) — bien "
            f"au-delà d'une coupure ordinaire, qui se rétablit en minutes. {CONDUITE}"
        )
    return (
        f"Bridge WhatsApp déconnecté (état : {etat}). Reconnexion requise via "
        "Admin → WhatsApp → Statut."
    )
