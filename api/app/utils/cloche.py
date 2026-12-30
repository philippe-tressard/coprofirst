"""La CLOCHE — une seule porte, qui obéit au profil (#1187, 23/09/2026).

## La règle posée par l'utilisateur

> « Aucun mail (ou autre notification) n'est envoyé autre que ceux précisés
>   dans la section Diffusion ou dans sa configuration profil. »

Les courriels passaient déjà par une porte (`utils/email.send_email`) qui lit
le profil (`utils/preferences_mail.mail_autorise`). La cloche, non : vingt-deux
`Notification(...)` étaient écrits à la main, dans treize fichiers, et partaient
sans condition. Le profil porte désormais les mêmes réglages pour la cloche —
**mon bâtiment / autres bâtiments** —, cochés par défaut : rien ne disparaît
sans un geste du résident.

## Deux portes, et seulement deux

| Porte | Quand | Le profil décide ? |
|---|---|---|
| `sonner` | un contenu : une affaire, un document, un sondage, une réponse… | **oui** |
| `sonner_systeme` | ce qui concerne le COMPTE ou une tâche du conseil | non — avec son **motif**, pris dans `MOTIFS_SYSTEME` |

🔒 `tests/test_cloche_porte_unique.py` refuse un `Notification(` construit
ailleurs qu'ici, et un motif système qui ne serait pas déclaré.

## Dans la langue du destinataire (#3298)

Décision de Philippe du 09/12/2026 (#3291) : une notification se RÉDIGE dans la langue
de qui la reçoit, au moment où elle part — elle se stocke ainsi. Les appelants écrivent
leur titre et leur corps en français, tels qu'aujourd'hui ; `_poser` les reconnaît dans
la section `notifications` du catalogue (`utils/messages_api`) et les rend dans la langue
du compte (`langue.langue_des_envois`). Ce qui n'y est pas — un corps saisi, une
description — passe tel qu'écrit : le contenu de la copropriété reste dans sa langue.
🔒 `tests/test_cloche_langue.py` refuse un titre ou un corps écrit par le code qui
manque au catalogue.
"""

from __future__ import annotations

from typing import Iterable, Optional

from sqlmodel import Session

from app.models.core import Notification, Utilisateur
from app.utils.langue import LANGUE_PAR_DEFAUT, LANGUES, langue_des_envois
from app.utils.messages_api import traduire
from app.utils.preferences_mail import cloche_autorisee
from app.utils.push.porte import noter

#: Les envois qui ne se règlent PAS dans le profil — chacun avec sa raison.
#: Un motif ajouté ici est une décision : le contrôle refuse un motif inconnu.
MOTIFS_SYSTEME: dict[str, str] = {
    "compte": "la vie du compte — validation, rôle, profil, bannissement : "
    "c'est à la personne elle-même, et elle doit le savoir",
    "sa_demande": "la réponse à une demande que la personne a faite elle-même "
    "(commande d'accès, accès enregistré à son nom)",
    "moderation": "un signalement à modérer : l'obligation du conseil, pas un contenu",
    "tache_du_conseil": "un geste attendu du conseil (interphone d'un arrivant, "
    "courriel entrant à reporter) : une tâche, pas une information",
    "suppression_compte": "une suppression de compte : la demande à traiter, ou le compte "
    "que son titulaire vient d'effacer, avec sa raison (#2699)",
    "bug": "un bogue signalé : il revient au gestionnaire du site, et à lui seul (#1191)",
    "rattachement": "un locataire rattaché à son bailleur par le seul nom : le gestionnaire vérifie (#1136)",
    "lot_rendu": "un locataire a rendu un lot à son bailleur : ses badges lui reviennent et le "
    "lot est de nouveau à louer, il doit le savoir (#4055)",
    "vente": "un lot vendu, ou sa vente annulée : le vendeur, l'acheteur et le locataire doivent "
    "savoir que leurs droits sur ce lot ont changé (#4129)",
    "objet_commun": "une clé ou un matériel de la copropriété confié à la personne, ou attendu d'elle : "
    "elle en répond, et le conseil compte sur son retour (#4362)",
    "relecture_transcription": "la transcription d'un PV d'AG par l'assistant, que "
    "l'administration relit avant qu'elle serve aux questions au règlement",
}


#: Les champs d'une notification qui se lisent : rédigés dans la langue du destinataire.
CHAMPS_REDIGES: tuple[str, ...] = ("titre", "corps")


def rediger(champs: dict, langue: str) -> dict:
    """PURE. Les champs, le titre et le corps rendus dans la langue (#3298).

    En français, rien ne se recompose : la notification est celle d'aujourd'hui, à l'octet.
    """
    if langue == LANGUE_PAR_DEFAUT:
        return champs
    return {
        cle: traduire(valeur, langue, "notifications")[0]
        if cle in CHAMPS_REDIGES and isinstance(valeur, str)
        else valeur
        for cle, valeur in champs.items()
    }


def redactions(titre: str) -> set[str]:
    """Le titre tel qu'il a pu être STOCKÉ, dans chaque langue : une notification se
    rédige pour son destinataire, et qui la recherche par son titre la cherche dans toutes."""
    return {rediger({"titre": titre}, langue)["titre"] for langue in LANGUES}


def _poser(
    session: Session, destinataire: Utilisateur | None, destinataire_id: int, champs: dict
) -> None:
    champs = rediger(champs, langue_des_envois(destinataire))
    session.add(Notification(destinataire_id=destinataire_id, **champs))
    #  La seule porte des notifications push (#2493) : une cloche qui sonne
    #  avertit les téléphones du destinataire, après le commit, si le service est
    #  allumé — et si c'est une alerte ⚡ (#2789, #4325, `porte.TYPE_POUSSE`).
    noter(
        session,
        destinataire_id,
        urgente=bool(champs.get("urgente", False)),
        type_notification=str(champs.get("type", "")),
    )


def sonner(
    session: Session,
    *,
    destinataire_id: Optional[int],
    batiments: Optional[Iterable[int]] = None,
    **champs,
) -> bool:
    """Un contenu : la cloche sonne si le profil du destinataire l'accepte.

    `batiments` : ceux que le contenu concerne, quand on les connaît — `None`
    vaut « chez moi » (`preferences_mail`). Rend `True` si la cloche a sonné.
    """
    #  Personne à prévenir : l'auteur d'une affaire dont le compte a été
    #  supprimé (#1688). Les cinq gestes qui « préviennent l'auteur » passent ici.
    if destinataire_id is None:
        return False
    destinataire = session.get(Utilisateur, destinataire_id)
    if destinataire is None or not cloche_autorisee(destinataire, batiments):
        return False
    _poser(session, destinataire, destinataire_id, champs)
    return True


def sonner_systeme(session: Session, motif: str, *, destinataire_id: int, **champs) -> None:
    """Ce qui concerne le compte ou une tâche du conseil — hors profil, motif déclaré."""
    if motif not in MOTIFS_SYSTEME:
        raise ValueError(f"motif système non déclaré : {motif!r} (utils/cloche.MOTIFS_SYSTEME)")
    _poser(session, session.get(Utilisateur, destinataire_id), destinataire_id, champs)


__all__ = ["MOTIFS_SYSTEME", "redactions", "rediger", "sonner", "sonner_systeme"]
