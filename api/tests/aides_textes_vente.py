"""Les textes sur la vente d'un lot, tels que Philippe les a acceptés le 26/12/2026 (#4129).

Seconde page, onze passages repris après relecture face au code. Les changer est sa décision :
`test_politique_vente.py` compare à eux ce que le site sert, mot pour mot, dans les deux langues.
"""

COLLECTE = {
    "fr": (
        "Vente d'un lot : le conseil syndical peut enregistrer la vente d'un lot : sa "
        "date, le vendeur et l'acheteur. Si l'acheteur n'a pas encore de compte, son "
        "nom ou celui de sa société est noté, pour lui rattacher le lot quand son "
        "compte sera validé, et pour ne plus tenir compte du nom de l'ancien "
        "copropriétaire dans les tableaux importés. Le conseil syndical et "
        "l'administrateur lisent la date et les noms sur la fiche du lot. Le vendeur, "
        "l'acheteur et le locataire qui ont alors un compte actif sont prévenus de la "
        "vente, ou de son annulation, dans l'application, et par courriel sauf s'ils "
        "ont coupé les courriels de leur bâtiment ; ce message ne nomme pas les autres "
        "personnes. Pour pouvoir annuler une vente enregistrée par erreur, le site "
        "garde aussi la situation d'avant : rattachement au lot, bail, badges et "
        "télécommandes, demandes de badge, mandat de gestion, délégation à un aidant, "
        "profil et rôles des comptes, et les notes du vendeur sur le bail et les objets "
        "remis. Ces notes ne sont montrées à personne ; elles reviennent au vendeur si "
        "la vente est annulée avant leur effacement. Le locataire en place reste le "
        "locataire du lot : le nouveau copropriétaire, devenu son bailleur, lit son "
        "nom, ses coordonnées, les dates du bail, les objets et les badges remis, mais "
        "ni les notes du vendeur, ni les commentaires et l'historique d'avant "
        "l'enregistrement de la vente. Si ce nouveau copropriétaire est membre du "
        "conseil syndical ou administrateur, il lit l'historique entier, comme pour "
        "tous les lots."
    ),
    "en": (
        "Sale of a unit: the co-owners' council may record the sale of a unit: its "
        "date, the seller and the buyer. If the buyer does not have an account yet, "
        "their name or their company's name is noted, so that the unit can be linked to "
        "them once their account is approved, and so that the previous co-owner's name "
        "in the imported spreadsheets is no longer relied on. The co-owners' council "
        "and the administrator read the date and the names on the unit's record. The "
        "seller, the buyer and the tenant, if they have an active account at that time, "
        "are told of the sale, or of its cancellation, in the application, and by email "
        "unless they have turned off emails for their building; this message does not "
        "name the other people. So that a sale recorded by mistake can be cancelled, "
        "the site also keeps the situation before it: link to the unit, lease, access "
        "fobs and car park remotes, access fob requests, management mandate, delegation "
        "to a carer, profile and roles of the accounts, and the seller's notes on the "
        "lease and the handover items. These notes are shown to nobody; they go back to "
        "the seller if the sale is cancelled before they are erased. The tenant in "
        "place remains the tenant of the unit: the new co-owner, now their landlord, "
        "reads their name, their contact details, the lease dates, and the handover "
        "items and access fobs handed over, but not the seller's notes, nor the "
        "comments and history from before the sale was recorded. If this new co-owner "
        "is a member of the co-owners' council or an administrator, they read the whole "
        "history, as for every unit."
    ),
}

PERSONNE_SANS_COMPTE = {
    "fr": (
        "Le conseil syndical peut noter le nom de l'acheteur d'un lot qui n'a pas encore de compte."
    ),
    "en": (
        "The co-owners' council may note the name of the buyer of a unit who does not "
        "have an account yet."
    ),
}

CONSERVATION = {
    "fr": (
        "Vente d'un lot : le nom d'un acheteur sans compte est effacé si l'acheteur le "
        "demande, quand le site reconnaît son compte et lui rattache le lot, ou quand "
        "la vente est annulée, et au plus tard deux ans après l'enregistrement. Sauf "
        "demande d'effacement, il est gardé jusqu'à ce terme quand la personne ne crée "
        "pas de compte, ou quand le site ne peut pas la reconnaître avec certitude (par "
        "exemple société, homonymes, prénom non noté, nom écrit autrement, compte créé "
        "avant l'enregistrement de la vente), sauf si le conseil syndical confirme "
        "lui-même qu'il s'agit de l'acheteur. Une fois reconnu ou confirmé, son compte "
        "reste lié à la vente, et la fiche du lot le nomme comme acheteur de cette "
        "vente jusqu'au même terme. Les notes du vendeur sont effacées dans la semaine "
        "qui suit le moment où la vente ne peut plus être annulée. Au bout de deux ans, "
        "l'enregistrement ne dit plus qui a vendu ni qui a acheté, et ce qui permettait "
        "de l'annuler est effacé ; il reste la date et les lots. L'enregistrement d'une "
        "vente annulée est supprimé en entier dans le même délai. L'ancien lien du "
        "vendeur avec le lot, et celui de son gestionnaire, sont désactivés, puis "
        "supprimés avec leur compte. Si le vendeur reste locataire du lot, son lien "
        "devient celui d'un locataire. L'historique du bail garde la mention de la "
        "vente et de son annulation, avec le nom de la personne qui a fait chacun de "
        "ces gestes, pour la durée prévue pour cet historique. Ces mentions ne nomment "
        "ni le vendeur ni l'acheteur ; chacun reste nommé sur les lignes de ses propres "
        "gestes."
    ),
    "en": (
        "Sale of a unit: the name of a buyer without an account is erased if the buyer "
        "asks for it, when the site recognises their account and links the unit to it, "
        "or when the sale is cancelled, and at the latest two years after the sale is "
        "recorded. Unless erasure is requested, it is kept until then when the person "
        "does not create an account, or when the site cannot recognise them with "
        "certainty (for example company, people with the same name, first name not "
        "noted, name spelt differently, account created before the sale was recorded), "
        "unless the co-owners' council itself confirms that they are the buyer. Once "
        "recognised or confirmed, their account stays linked to the sale, and the "
        "unit's record names them as the buyer in that sale until the same date. The "
        "seller's notes are erased within a week of the sale no longer being able to be "
        "cancelled. After two years, the record no longer says who sold or who bought, "
        "and what allowed the sale to be cancelled is erased; the date and the units "
        "remain. The record of a cancelled sale is deleted in full within the same "
        "period. The seller's former link to the unit, and that of their letting agent, "
        "are made inactive, then deleted with their account. If the seller stays on as "
        "a tenant of the unit, their link becomes a tenant's link. The lease history "
        "keeps a mention of the sale and of its cancellation, with the name of the "
        "person who did each of these, for the period that applies to that history. "
        "These mentions name neither the seller nor the buyer; each remains named on "
        "the lines for their own actions."
    ),
}

HISTORIQUE_DU_BAIL = {
    "fr": (
        "Quand le lot est vendu, le bail en cours passe au nouveau copropriétaire, qui "
        "ne lit que ce qui suit l'enregistrement de la vente, sauf s'il est membre du "
        "conseil syndical ou administrateur."
    ),
    "en": (
        "When the unit is sold, the current lease passes to the new co-owner, who reads "
        "only what follows the recording of the sale, unless they are a member of the "
        "co-owners' council or an administrator."
    ),
}

LIMITATION = {
    "fr": (
        "limitation (art. 18), c'est-à-dire demander que vos données soient gardées "
        "sans être utilisées,"
    ),
    "en": (
        "restriction (Article 18), that is, asking for your data to be kept without being used,"
    ),
}

REMISE = {
    "fr": (
        "Achat de votre lot : ce que le site de la résidence note sur vous\n\nLe conseil "
        "syndical a enregistré la vente du 26 décembre 2026 sur le site de la "
        "résidence, https://5hostachy.fr. Il y a noté votre nom, votre prénom s'il est "
        "connu, ou le nom de votre société, avec la date et les lots achetés. Si un lot "
        "est loué, il y a noté aussi qui en devient le bailleur, si cela a été précisé. "
        "Le conseil syndical a reçu ces informations lors de la vente, par le syndic, "
        "le vendeur, le notaire ou vous-même.\n\nVotre nom sert à vous rattacher votre "
        "lot quand vous aurez un compte, et à ne plus tenir compte du nom de l'ancien "
        "copropriétaire. La base légale est l'intérêt légitime (article 6-1-f du RGPD) "
        "à tenir à jour qui possède chaque lot et qui a accès à la résidence.\n\nSeuls le "
        "conseil syndical et l'administrateur du site lisent ce nom. Il est effacé "
        "quand le site reconnaît votre compte, quand le conseil syndical confirme que "
        "ce compte est le vôtre, ou si la vente est annulée. Une fois reconnu, votre "
        "compte reste lié à la vente, et la fiche du lot montre alors votre nom comme "
        "acheteur. Le nom noté et ce lien sont effacés au plus tard 2 ans après "
        "l'enregistrement de la vente. Une copie de sauvegarde peut les garder jusqu'à "
        "son remplacement.\n\nVous pouvez demander à lire ces informations, à les faire "
        "corriger ou effacer, ou à en limiter l'usage, et vous opposer à ce qu'elles "
        "soient gardées : écrivez à contact@5hostachy.fr. Vous pouvez aussi adresser "
        "une réclamation à la CNIL, l'autorité française de protection des données : "
        "www.cnil.fr.\n\nLa politique de confidentialité dit qui est responsable de ces "
        "données, par quelles entreprises elles passent et dans quels pays : "
        "https://5hostachy.fr/politique-de-confidentialite"
    ),
    "en": (
        "Buying your unit: what the residence's website notes about you\n\nThe co-owners' "
        "council has recorded the sale of 26 December 2026 on the residence's website, "
        "https://5hostachy.fr. It noted your surname, your first name if known, or your "
        "company's name, with the date and the units bought. If a unit is let, it also "
        "noted who becomes its landlord, if this was specified. The co-owners' council "
        "received this information at the time of the sale, from the managing agent, "
        "the seller, the notary or you.\n\nYour name is used to link your unit to you "
        "once you have an account, and to no longer rely on the previous co-owner's "
        "name. The legal basis is the legitimate interest (Article 6(1)(f) GDPR) in "
        "keeping up to date who owns each unit and who has access to the "
        "residence.\n\nOnly the co-owners' council and the site administrator read this "
        "name. It is erased when the site recognises your account, when the co-owners' "
        "council confirms that this account is yours, or if the sale is cancelled. Once "
        "recognised, your account stays linked to the sale, and the unit's record then "
        "shows your name as the buyer. The name noted and this link are erased at the "
        "latest 2 years after the sale is recorded. A backup copy may keep them until "
        "it is replaced.\n\nYou may ask to read this information, to have it corrected or "
        "erased, or to have its use restricted, and object to it being kept: write to "
        "contact@5hostachy.fr. You may also lodge a complaint with the CNIL, the French "
        "data protection authority: www.cnil.fr.\n\nThe privacy policy says who is "
        "responsible for these data, which companies they pass through and in which "
        "countries: https://5hostachy.fr/politique-de-confidentialite"
    ),
}

__all__ = [
    "COLLECTE",
    "CONSERVATION",
    "HISTORIQUE_DU_BAIL",
    "LIMITATION",
    "PERSONNE_SANS_COMPTE",
    "REMISE",
]
