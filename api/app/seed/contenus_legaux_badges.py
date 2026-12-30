"""Une demande de badge et son suivi, dans la politique (#4370, migration 0451).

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
    "le suivi du conseil syndical\xa0: les codes remis, qui a fait chaque étape et quand, qui a "
    "remis le badge, le jour et le lieu, le montant facturé et un commentaire du conseil, que lui "
    "seul et l'administration lisent. Pour la facturation, le syndic reçoit le nom du "
    "propriétaire, le lot, les codes, la date de remise, le montant et, si le demandeur est "
    "locataire, son nom. Le bailleur est prévenu de la demande de son locataire. Aucun "
    "commentaire n'est transmis au syndic ni au bailleur.</li>"
)

#: « 5. Durée de conservation » — après `CONSERVATION_CLES_ET_MATERIEL`.
CONSERVATION_DEMANDES_DE_BADGE = (
    "<li>Demandes de badge ou de télécommande\xa0: les commentaires, le motif d'un refus et le nom "
    "écrit à la main de la personne qui a remis le badge sont effacés "
    f"{duree_annoncee(CONSERVATION_TEXTES_JOURS, LANGUE_PAR_DEFAUT)} après la fin de la demande. La "
    "demande est supprimée avec le compte.</li>"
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
    "then the follow-up by the co-owners' council: the codes handed over, who completed each step "
    "and when, who handed over the access fob, the day and the place, the amount billed and a "
    "comment by the co-owners' council, which only it and the administrators read. For billing, the "
    "managing agent receives the owner's name, the unit, the codes, the handover date, the amount "
    "and, if the requester is a tenant, their name. The landlord is told of their tenant's "
    "request. No comment is passed on to the managing agent or to the landlord.</li>"
)

CONSERVATION_DEMANDES_DE_BADGE_EN = (
    "<li>Requests for an access fob or a remote control: the comments, the reason for a refusal "
    "and the name, typed by hand, of the person who handed over the access fob are deleted "
    f"{duree_annoncee(CONSERVATION_TEXTES_JOURS, 'en')} after the end of the request. The request is "
    "deleted with the account.</li>"
)

__all__ = [
    "CONSERVATION_DEMANDES_DE_BADGE",
    "CONSERVATION_DEMANDES_DE_BADGE_EN",
    "DEMANDES_DE_BADGE",
    "DEMANDES_DE_BADGE_EN",
    "PASSAGES_DEMANDES",
]
