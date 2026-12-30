"""Une demande de badge et son suivi, dans la politique (#4370, migration 0455).

Le conseil syndical traite la demande étape par étape (`utils/demandes_acces`) : la politique dit
ce qui est noté, qui le lit et ce que le syndic en reçoit (« 2. Données collectées », après les
clés et le matériel), puis combien de temps (« 5. Durée de conservation »). La durée est celle
que `demandes_acces/conservation` applique.

La demande d'une personne SANS compte (migration 0458) : son nom est noté, elle ne reçoit rien, et
la demande entière s'efface un an après sa fin — les deux phrases que Philippe a acceptées le
30/12/2026. Les passages de la 0455 restent tels qu'elle les a posés : c'est eux que la 0458 change.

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

_RIEN_AU_BAILLEUR = "Aucun commentaire n'est transmis au syndic ni au bailleur."
_AVEC_LE_COMPTE = "La demande est supprimée avec le compte de la personne qui l'a faite."
#: Les deux phrases acceptées, au mot près. « Un an » : `CONSERVATION_TEXTES_JOURS`, en toutes
#: lettres (🔒 `test_politique_demande_sans_compte.py`).
SANS_COMPTE = (
    "Le conseil syndical peut aussi enregistrer une demande pour une personne sans compte\xa0: son "
    "nom y est alors noté, et elle ne reçoit aucun message du site."
)
CONSERVATION_SANS_COMPTE = (
    "La demande d'une personne sans compte est supprimée un an après sa fin ou, si elle reste "
    "ouverte, un an après le dernier geste fait sur elle."
)
#: (passage d'avant, passage servi) : ce que la 0458 pose.
PASSAGES_SANS_COMPTE = (
    (_RIEN_AU_BAILLEUR, f"{_RIEN_AU_BAILLEUR} {SANS_COMPTE}"),
    (_AVEC_LE_COMPTE, f"{_AVEC_LE_COMPTE} {CONSERVATION_SANS_COMPTE}"),
)
DEMANDES_DE_BADGE_SERVI = DEMANDES_DE_BADGE.replace(*PASSAGES_SANS_COMPTE[0])
CONSERVATION_DEMANDES_DE_BADGE_SERVI = CONSERVATION_DEMANDES_DE_BADGE.replace(
    *PASSAGES_SANS_COMPTE[1]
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
    "and the amount. No comment is passed on to the managing agent or to the landlord. "
    "The co-owners' council may also record a request for a person without an account: their name is "
    "then noted in it, and they receive no message from the site.</li>"
)

CONSERVATION_DEMANDES_DE_BADGE_EN = (
    "<li>Requests for an access fob or a remote control: the comments and the reason for a refusal "
    f"are erased from the request {duree_annoncee(CONSERVATION_TEXTES_JOURS, 'en')} after it ends "
    "or, if it stays open, after the last action on it; the name, as typed in, of the person who "
    f"handed over the access fob is erased {duree_annoncee(CONSERVATION_TEXTES_JOURS, 'en')} after "
    "the handover; a notification that repeats them is kept for as long as notifications are. The "
    "request is deleted with the account of the person who made it. The request of a person without "
    "an account is deleted one year after it ends or, if it stays open, one year after the last "
    "action on it.</li>"
)

__all__ = [
    "CONSERVATION_DEMANDES_DE_BADGE",
    "CONSERVATION_DEMANDES_DE_BADGE_EN",
    "CONSERVATION_DEMANDES_DE_BADGE_SERVI",
    "DEMANDES_DE_BADGE",
    "DEMANDES_DE_BADGE_EN",
    "DEMANDES_DE_BADGE_SERVI",
    "PASSAGES_DEMANDES",
    "PASSAGES_SANS_COMPTE",
]
