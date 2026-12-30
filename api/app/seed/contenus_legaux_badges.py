"""Une demande de badge et son suivi, dans la politique (#4370, migration 0455).

Le conseil syndical traite la demande étape par étape (`utils/demandes_acces`) : la politique dit
ce qui est noté, qui le lit et ce que le syndic en reçoit (« 2. Données collectées », après les
clés et le matériel), puis combien de temps (« 5. Durée de conservation »). La durée est celle
que `demandes_acces/conservation` applique.

L'anglais suit le français ; il n'est servi que relu (`utils/textes_legaux/traductions`).
"""

from __future__ import annotations

from app.seed.contenus_legaux_conservation_donnees import duree_annoncee
from app.seed.contenus_legaux_materiel import CLES_ET_MATERIEL, CONSERVATION_CLES_ET_MATERIEL
from app.utils.demandes_acces.conservation import CONSERVATION_TEXTES_JOURS
from app.utils.langue import LANGUE_PAR_DEFAUT

#: « 2. Données collectées » — après `CLES_ET_MATERIEL`.
DEMANDES_DE_BADGE = (
    "<li><strong>Demandes de badge ou de télécommande\xa0:</strong> le type, la quantité, le lot, "
    "le motif (perte, vol ou badge supplémentaire) et, si vous l'écrivez, un commentaire\xa0; puis "
    "le suivi du conseil syndical\xa0: le badge perdu ou volé, les codes remis, qui a fait chaque "
    "étape et quand, qui a remis le badge, le jour et le lieu, le montant facturé, le motif d'un "
    "refus et un commentaire du conseil, que lui seul et l'administration lisent. Vous lisez les "
    "codes, qui a remis le badge, quand et où, ou le motif du refus. Pour la facturation, le syndic "
    "reçoit le type, la quantité, le lot, les codes, la date de remise, le montant, le nom du "
    "propriétaire, s'il s'agit d'un remplacement ou d'un badge supplémentaire et, si le demandeur "
    "est locataire, son nom. Le bailleur qui a un compte est prévenu de la demande de son "
    "locataire, avec le nom de celui-ci et le lot\xa0; une fois la facturation envoyée, il reçoit "
    "les codes, la date de remise et le montant. Aucun commentaire n'est transmis au syndic ni au "
    "bailleur.</li>"
)

#: « 5. Durée de conservation » — après `CONSERVATION_CLES_ET_MATERIEL`.
CONSERVATION_DEMANDES_DE_BADGE = (
    "<li>Demandes de badge ou de télécommande\xa0: les commentaires et le motif d'un refus sont "
    "effacés de la demande "
    f"{duree_annoncee(CONSERVATION_TEXTES_JOURS, LANGUE_PAR_DEFAUT)} après sa fin ou, si elle reste "
    "ouverte, après le dernier geste fait sur elle\xa0; le nom saisi de la personne qui a remis le "
    f"badge l'est {duree_annoncee(CONSERVATION_TEXTES_JOURS, LANGUE_PAR_DEFAUT)} après la remise\xa0; "
    "une notification qui les reprend suit la durée des notifications. La demande est supprimée "
    "avec le compte de la personne qui l'a faite.</li>"
)

#: (passage d'avant, passage servi), sous la forme du gabarit : ce que la migration pose.
PASSAGES_DEMANDES = (
    (CLES_ET_MATERIEL, CLES_ET_MATERIEL + DEMANDES_DE_BADGE),
    (
        CONSERVATION_CLES_ET_MATERIEL,
        CONSERVATION_CLES_ET_MATERIEL + CONSERVATION_DEMANDES_DE_BADGE,
    ),
)

DEMANDES_DE_BADGE_EN = (
    "<li><strong>Requests for an access fob or a remote control:</strong> the type, the quantity, "
    "the unit, the reason (loss, theft or additional access fob) and, if you write one, a comment; "
    "then the follow-up by the co-owners' council: the lost or stolen access fob, the codes handed "
    "over, who completed each step and when, who handed over the access fob, the day and the place, "
    "the amount billed, the reason for a refusal and a comment by the co-owners' council, which "
    "only it and the administrators read. You can read the codes, who handed over the access fob, "
    "when and where, or the reason for the refusal. For billing, the managing agent receives the "
    "type, the quantity, the unit, the codes, the handover date, the amount, the owner's name, "
    "whether it is a replacement or an additional access fob and, if the requester is a tenant, "
    "their name. A landlord who has an account is told of their tenant's request, with the tenant's "
    "name and the unit; once the billing has been sent, they receive the codes, the handover date "
    "and the amount. No comment is passed on to the managing agent or to the landlord.</li>"
)

CONSERVATION_DEMANDES_DE_BADGE_EN = (
    "<li>Requests for an access fob or a remote control: the comments and the reason for a refusal "
    f"are erased from the request {duree_annoncee(CONSERVATION_TEXTES_JOURS, 'en')} after it ends "
    "or, if it stays open, after the last action on it; the name, as typed in, of the person who "
    f"handed over the access fob is erased {duree_annoncee(CONSERVATION_TEXTES_JOURS, 'en')} after "
    "the handover; a notification that repeats them is kept for as long as notifications are. The "
    "request is deleted with the account of the person who made it.</li>"
)

__all__ = [
    "CONSERVATION_DEMANDES_DE_BADGE",
    "CONSERVATION_DEMANDES_DE_BADGE_EN",
    "DEMANDES_DE_BADGE",
    "DEMANDES_DE_BADGE_EN",
    "PASSAGES_DEMANDES",
]
