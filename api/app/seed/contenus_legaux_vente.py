"""La vente d'un lot dans la politique de confidentialité (#4129).

Le conseil enregistre une vente : le site note l'acheteur, même sans compte, et garde de quoi
l'annuler. Textes acceptés mot pour mot par Philippe le 26/12/2026 ; ils disent ce que le code
fait (`utils/vente_*`, `utils/purge_ventes`) : changer l'un change l'autre. La durée se
compose de la constante que la purge applique.

Lu par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la migration de la politique (texte
servi). L'anglais n'est servi que relu par un juriste (`utils/textes_legaux/traductions`).
"""

from app.seed.contenus_legaux_destinataires import (
    CONSERVATION_HISTORIQUE_LOCATIONS,
    PERSONNES_SANS_COMPTE_POINTS,
)
from app.seed.contenus_legaux_personnes_exterieures import PERSONNES_EXTERIEURES
from app.utils.dates_fr import duree_conservation
from app.utils.ventes import CONSERVATION_VENTES_JOURS

#: Le texte accepté écrit la durée en lettres ; une autre valeur se dirait en chiffres.
_EN_LETTRES = {"fr": {"2": "deux"}, "en": {"2": "two"}}


def duree_en_lettres(jours: int, langue: str) -> str:
    nombre, unite = duree_conservation(jours, langue=langue).split(" ")
    return f"{_EN_LETTRES[langue].get(nombre, nombre)} {unite}"


def _duree(langue: str) -> str:
    return duree_en_lettres(CONSERVATION_VENTES_JOURS, langue)


#: « 2. Données collectées », après les personnes extérieures.
VENTE_D_UN_LOT = (
    "<li><strong>Vente d'un lot\xa0:</strong> le conseil syndical peut enregistrer la vente "
    "d'un lot\xa0: sa date, le vendeur et l'acheteur. Si l'acheteur n'a pas encore de "
    "compte, son nom ou celui de sa société est noté, pour lui rattacher le lot quand son "
    "compte sera validé, et pour ne plus tenir compte du nom de l'ancien copropriétaire "
    "dans les tableaux importés. Le conseil syndical et l'administrateur lisent la date "
    "et les noms sur la fiche du lot. Le vendeur, l'acheteur et le locataire qui ont "
    "alors un compte actif sont prévenus de la vente, ou de son annulation, dans "
    "l'application, et par courriel sauf s'ils ont coupé les courriels de leur bâtiment\xa0; "
    "ce message ne nomme pas les autres personnes. Pour pouvoir annuler une vente "
    "enregistrée par erreur, le site garde aussi la situation d'avant\xa0: rattachement au "
    "lot, bail, badges et télécommandes, demandes de badge, mandat de gestion, délégation "
    "à un aidant, profil et rôles des comptes, et les notes du vendeur sur le bail et les "
    "objets remis. Ces notes ne sont montrées à personne\xa0; elles reviennent au vendeur si "
    "la vente est annulée avant leur effacement. Le locataire en place reste le locataire "
    "du lot\xa0: le nouveau copropriétaire, devenu son bailleur, lit son nom, ses "
    "coordonnées, les dates du bail, les objets et les badges remis, mais ni les notes du "
    "vendeur, ni les commentaires et l'historique d'avant l'enregistrement de la vente. "
    "Si ce nouveau copropriétaire est membre du conseil syndical ou administrateur, il "
    "lit l'historique entier, comme pour tous les lots.</li>"
)
VENTE_D_UN_LOT_EN = (
    "<li><strong>Sale of a unit:</strong> the co-owners' council may record the sale of a "
    "unit: its date, the seller and the buyer. If the buyer does not have an account yet, "
    "their name or their company's name is noted, so that the unit can be linked to them "
    "once their account is approved, and so that the previous co-owner's name in the "
    "imported spreadsheets is no longer relied on. The co-owners' council and the "
    "administrator read the date and the names on the unit's record. The seller, the "
    "buyer and the tenant, if they have an active account at that time, are told of the "
    "sale, or of its cancellation, in the application, and by email unless they have "
    "turned off emails for their building; this message does not name the other people. "
    "So that a sale recorded by mistake can be cancelled, the site also keeps the "
    "situation before it: link to the unit, lease, access fobs and car park remotes, "
    "access fob requests, management mandate, delegation to a carer, profile and roles of "
    "the accounts, and the seller's notes on the lease and the handover items. These "
    "notes are shown to nobody; they go back to the seller if the sale is cancelled "
    "before they are erased. The tenant in place remains the tenant of the unit: the new "
    "co-owner, now their landlord, reads their name, their contact details, the lease "
    "dates, and the handover items and access fobs handed over, but not the seller's "
    "notes, nor the comments and history from before the sale was recorded. If this new "
    "co-owner is a member of the co-owners' council or an administrator, they read the "
    "whole history, as for every unit.</li>"
)

#: « Personnes sans compte » : l'acheteur s'y ajoute, avant la phrase sur leurs droits.
ACHETEUR_SANS_COMPTE = (
    "Le conseil syndical peut noter le nom de l'acheteur d'un lot qui n'a pas encore de compte. "
)
ACHETEUR_SANS_COMPTE_EN = (
    "The co-owners' council may note the name of the buyer of a unit who does not have an "
    "account yet. "
)
_LEURS_DROITS = "Ces personnes ont les mêmes droits"
PERSONNES_SANS_COMPTE_VENTE = PERSONNES_SANS_COMPTE_POINTS.replace(
    _LEURS_DROITS, ACHETEUR_SANS_COMPTE + _LEURS_DROITS
)

#: « 5. Durée de conservation », après l'historique des baux, qui dit ce que lit l'acheteur.
CONSERVATION_VENTES = (
    "<li>Vente d'un lot\xa0: le nom d'un acheteur sans compte est effacé si l'acheteur le "
    "demande, quand le site reconnaît son compte et lui rattache le lot, ou quand la "
    f"vente est annulée, et au plus tard <strong>{_duree('fr')}</strong> après l'enregistrement. "
    "Sauf demande d'effacement, il est gardé jusqu'à ce terme quand la personne ne crée "
    "pas de compte, ou quand le site ne peut pas la reconnaître avec certitude (par "
    "exemple société, homonymes, prénom non noté, nom écrit autrement, compte créé avant "
    "l'enregistrement de la vente), sauf si le conseil syndical confirme lui-même qu'il "
    "s'agit de l'acheteur. Une fois reconnu ou confirmé, son compte reste lié à la vente, "
    "et la fiche du lot le nomme comme acheteur de cette vente jusqu'au même terme. Les "
    "notes du vendeur sont effacées dans la semaine qui suit le moment où la vente ne "
    f"peut plus être annulée. Au bout de <strong>{_duree('fr')}</strong>, l'enregistrement ne "
    "dit plus qui a vendu ni qui a acheté, et ce qui permettait de l'annuler est effacé\xa0; "
    "il reste la date et les lots. L'enregistrement d'une vente annulée est supprimé en "
    "entier dans le même délai. L'ancien lien du vendeur avec le lot, et celui de son "
    "gestionnaire, sont désactivés, puis supprimés avec leur compte. Si le vendeur reste "
    "locataire du lot, son lien devient celui d'un locataire. L'historique du bail garde "
    "la mention de la vente et de son annulation, avec le nom de la personne qui a fait "
    "chacun de ces gestes, pour la durée prévue pour cet historique. Ces mentions ne "
    "nomment ni le vendeur ni l'acheteur\xa0; chacun reste nommé sur les lignes de ses "
    "propres gestes.</li>"
)
CONSERVATION_VENTES_EN = (
    "<li>Sale of a unit: the name of a buyer without an account is erased if the buyer "
    "asks for it, when the site recognises their account and links the unit to it, or "
    f"when the sale is cancelled, and at the latest <strong>{_duree('en')}</strong> after the "
    "sale is recorded. Unless erasure is requested, it is kept until then when the person "
    "does not create an account, or when the site cannot recognise them with certainty "
    "(for example company, people with the same name, first name not noted, name spelt "
    "differently, account created before the sale was recorded), unless the co-owners' "
    "council itself confirms that they are the buyer. Once recognised or confirmed, their "
    "account stays linked to the sale, and the unit's record names them as the buyer in "
    "that sale until the same date. The seller's notes are erased within a week of the "
    f"sale no longer being able to be cancelled. After <strong>{_duree('en')}</strong>, the "
    "record no longer says who sold or who bought, and what allowed the sale to be "
    "cancelled is erased; the date and the units remain. The record of a cancelled sale "
    "is deleted in full within the same period. The seller's former link to the unit, and "
    "that of their letting agent, are made inactive, then deleted with their account. If "
    "the seller stays on as a tenant of the unit, their link becomes a tenant's link. The "
    "lease history keeps a mention of the sale and of its cancellation, with the name of "
    "the person who did each of these, for the period that applies to that history. These "
    "mentions name neither the seller nor the buyer; each remains named on the lines for "
    "their own actions.</li>"
)
BAIL_D_UN_LOT_VENDU = (
    " Quand le lot est vendu, le bail en cours passe au nouveau copropriétaire, qui ne "
    "lit que ce qui suit l'enregistrement de la vente, sauf s'il est membre du conseil "
    "syndical ou administrateur."
)
BAIL_D_UN_LOT_VENDU_EN = (
    " When the unit is sold, the current lease passes to the new co-owner, who reads only "
    "what follows the recording of the sale, unless they are a member of the co-owners' "
    "council or an administrator."
)
#: L'ancre est la FIN de la puce : en production elle s'ouvre comme au gabarit et se ferme comme
#: dans l'éditeur, une puce entière n'y serait trouvée sous aucune des deux formes.
_FIN_HISTORIQUE = "commentaires compris\xa0; le nom d'un auteur en disparaît avec son compte.</li>"
_FIN_HISTORIQUE_VENTE = _FIN_HISTORIQUE.removesuffix("</li>") + BAIL_D_UN_LOT_VENDU + "</li>"
CONSERVATION_HISTORIQUE_VENTE = (
    CONSERVATION_HISTORIQUE_LOCATIONS.removesuffix(_FIN_HISTORIQUE) + _FIN_HISTORIQUE_VENTE
)

#: « 6. Vos droits », après l'effacement : le texte remis à l'acheteur cite ce droit.
EFFACEMENT = "effacement (art.\xa017), "
LIMITATION = (
    "limitation (art.\xa018), c'est-à-dire demander que vos données soient gardées sans être "
    "utilisées, "
)
LIMITATION_EN = (
    "restriction (Article\xa018), that is, asking for your data to be kept without being used, "
)

#: (passage d'avant, passage servi), sous la forme du gabarit : ce que la migration pose.
PASSAGES_VENTE = (
    (PERSONNES_SANS_COMPTE_POINTS, PERSONNES_SANS_COMPTE_VENTE),
    (PERSONNES_EXTERIEURES, PERSONNES_EXTERIEURES + VENTE_D_UN_LOT),
    (_FIN_HISTORIQUE, _FIN_HISTORIQUE_VENTE + CONSERVATION_VENTES),
    (EFFACEMENT, EFFACEMENT + LIMITATION),
)

__all__ = [
    "ACHETEUR_SANS_COMPTE_EN",
    "BAIL_D_UN_LOT_VENDU_EN",
    "CONSERVATION_HISTORIQUE_VENTE",
    "CONSERVATION_VENTES",
    "CONSERVATION_VENTES_EN",
    "EFFACEMENT",
    "LIMITATION",
    "LIMITATION_EN",
    "PASSAGES_VENTE",
    "PERSONNES_SANS_COMPTE_VENTE",
    "VENTE_D_UN_LOT",
    "VENTE_D_UN_LOT_EN",
    "duree_en_lettres",
]
