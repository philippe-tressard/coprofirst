"""Comment un signalement quitte l'installation — par GitHub ou par le relais (#3734).

Spécification : `specs/architecture/remontee-bugs.md` §7. Sur le modèle des
notifications push (`utils/push/transport.py`) :

| Installation | Chemin |
|---|---|
| la référence | `remontees_bug/github.py`, en processus : elle seule détient la clé de l'App |
| une réplique | `inscription/client.demander_signalement` : la demande signée, le bail joint, au relais de la référence (`registre/relais_signalements.py`) |
| une installation d'essai | rien ne part : la référence n'est jamais appelée (règle 9) |

Les gestes reçoivent des valeurs TYPÉES — le `Signalement` à ouvrir, le `Sortant` à
commenter — et le texte posté se compose à la référence, par les mêmes fonctions sur les
deux chemins (`contrat.titre_du_ticket`, `contrat.corps_du_ticket`,
`sortants.ecrire_sortant`). Deux refus, ceux de `github.py` : `github.TicketDisparu` pour
un ticket que le relais ne sert plus à cette installation (410, et seulement lui : un 404
peut venir d'une route absente ou d'un proxy, et un ticket cru disparu emporte sa
décision), `github.RemonteeImpossible` pour tout le reste. La file et le dialogue les
appellent sans savoir quel chemin sert.
"""

from __future__ import annotations

import secrets
from datetime import datetime

from app.utils import horloge, installation
from app.utils.remontees_bug import github, sortants
from app.utils.remontees_bug.contrat import Signalement, corps_du_ticket, titre_du_ticket
from app.utils.remontees_bug.github import Commentaire

#: Le refus du relais qui dit un ticket absent, purgé ou d'une autre installation : le
#: dialogue cesse de le suivre. Un 404 n'en est pas un (route absente, proxy).
STATUTS_DISPARU = (410,)


def _demander(geste: str, **champs):
    """UN geste par le relais de la référence — ou les refus de `github.py`."""
    from app.inscription import client
    from app.registre.contrat import EnvoiSignalement

    envoi = EnvoiSignalement(
        geste=geste, emis_le=horloge.maintenant(), nonce=secrets.token_urlsafe(16), **champs
    )
    try:
        return client.demander_signalement(envoi)
    except client.RegistreInjoignable as exc:
        if getattr(exc, "statut", None) in STATUTS_DISPARU:
            raise github.TicketDisparu(str(exc)) from None
        raise github.RemonteeImpossible(str(exc)) from None


def disponible() -> bool:
    """Un chemin existe-t-il ? La clé de l'App ici, ou un bail pour joindre le relais."""
    if installation.est_reference():
        return github.configuree()
    from app.inscription import client

    return client.peut_relayer()


def ouvrir(signalement: Signalement) -> int:
    """Ouvre le ticket du signalement — une seule fois par dossier, même si l'on réessaie."""
    if installation.est_reference():
        return github.ouvrir_ticket(titre_du_ticket(signalement), corps_du_ticket(signalement))
    return _demander("ouvrir", signalement=signalement).numero


def lire(depuis: datetime) -> list[Commentaire]:
    """Les messages de l'éditeur depuis `depuis` — ceux des tickets de CETTE installation."""
    if installation.est_reference():
        return github.commentaires_depuis(depuis)
    return [
        Commentaire(m.id, m.numero, m.corps, m.association, m.auteur)
        for m in _demander("relever", depuis=depuis).messages
    ]


def commenter(numero: int, sortant: sortants.Sortant) -> int:
    """Ajoute la réponse de l'auteur, une clôture ou une décision ; rend son identifiant."""
    if installation.est_reference():
        return github.commenter(numero, sortants.ecrire_sortant(sortant))
    return _demander("commenter", numero=numero, sortant=sortant).commentaire_id


def clore(numero: int) -> None:
    """Ferme le ticket."""
    if installation.est_reference():
        github.clore(numero)
        return
    _demander("clore", numero=numero)


__all__ = ["STATUTS_DISPARU", "clore", "commenter", "disponible", "lire", "ouvrir"]
