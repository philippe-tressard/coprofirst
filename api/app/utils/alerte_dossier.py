"""L'ALERTE d'un dossier urgent — le téléphone du conseil et de l'administration sonne (#4325).

## La décision de Philippe (29/12/2026)

« Oui, fais sonner » : elle étend celle du 18/11/2026 (`utils/alerte_actualite`), qui
réservait la sonnerie aux actualités ⚡. L'alerte se pose par la même fonction
(`poser_l_alerte`) ; seuls changent qui la reçoit et ce qui la déclenche :

| Question | Tranchée |
|---|---|
| Qui reçoit | le conseil et l'administration (`destinataires.membres_cs_ou_admin`), s'ils LISENT le dossier (`ticket_visible`), chacun selon son profil ; l'auteur du geste excepté. Ni les autres résidents, ni le syndic |
| Quand | le dossier est créé urgent, ou le DEVIENT : une fois par passage |
| Quel geste | celui de n'importe qui peut marquer le dossier urgent, son auteur compris |

Le syndic garde la cloche ordinaire de tout dossier créé urgent, sans sonnerie, et rien
quand un dossier le devient. S'il ne peut pas l'ouvrir, l'avis est NEUTRE : ni titre, ni
texte, ni lien (décision du même jour, #4327, `routers/tickets/arrivee`).
Qui est aussi du conseil ou de l'administration suit leur règle : un seul avis.

## Le passage se juge sur l'ÉTAT, pas sur l'option

L'urgence d'un dossier est sa priorité, et deux champs l'écrivent : `urgente`
(`appliquer_options`) et `priorite` (correction par le conseil), que la liste des options
changées ne montre pas. L'appelant relève donc `presse(ticket)` AVANT le geste.

Un bogue n'est pas l'affaire du conseil (#1191) : il ne presse pas pour lui, et le jour
où il devient un dossier de la copropriété, son urgence est neuve. Une actualité urgente
devenue dossier a déjà sonné : elle ne resonne pas.

🔒 `tests/test_alerte_dossier.py` — y compris : aucune écriture de la priorité hors des
chemins qui appellent cette alerte.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import Ticket, Utilisateur
from app.utils.alerte_actualite import poser_l_alerte
from app.utils.categories_ticket import ticket_urgent
from app.utils.destinataires import membres_cs_ou_admin
from app.utils.nature_affaire import est_actualite, est_bug

#: Ce que la cloche dit d'un dossier urgent sans rien en citer : l'avis du syndic qui ne le
#: lit pas ; le corps sert aussi à l'alerte d'un dossier sans texte.
TITRE_NEUTRE = "Dossier urgent de la résidence"
CORPS_DE_REPLI = "Dossier urgent de la résidence."


def presse(ticket: Ticket) -> bool:
    """PURE. L'urgence de ce dossier a-t-elle pu être dite au conseil ?"""
    return ticket_urgent(ticket) and not est_bug(ticket.categorie)


def sonner_chez_le_conseil(
    session: Session,
    ticket: Ticket,
    auteur: Utilisateur | None,
    *,
    titre: str,
    suite: str | None = None,
) -> set[int]:
    """Pose l'alerte chez le conseil et l'administration — rend les comptes prévenus.

    Ne valide pas la transaction : l'appelant le fait, et le téléphone sonne après.
    """
    return poser_l_alerte(
        session,
        ticket,
        [c for c in membres_cs_ou_admin(session) if auteur is None or c.id != auteur.id],
        titre=titre,
        suite=suite,
        repli=CORPS_DE_REPLI,
    )


def sonner_si_devenu_urgent(
    session: Session,
    ticket: Ticket,
    auteur: Utilisateur,
    *,
    pressait: bool,
    suite: str | None = None,
) -> set[int]:
    """L'alerte d'un dossier EXISTANT que ce geste rend urgent — rend les comptes prévenus.

    `pressait` : `presse(ticket)` relevé avant le geste. `suite` : le texte de la Suite qui
    le rend urgent, que l'alerte cite à la place de la description.
    """
    if pressait or not presse(ticket) or est_actualite(ticket):
        return set()
    return sonner_chez_le_conseil(session, ticket, auteur, titre=f"⚡ {ticket.titre}", suite=suite)


__all__ = [
    "CORPS_DE_REPLI",
    "TITRE_NEUTRE",
    "presse",
    "sonner_chez_le_conseil",
    "sonner_si_devenu_urgent",
]
