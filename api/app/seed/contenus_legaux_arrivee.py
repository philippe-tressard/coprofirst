"""L'arrivée ou l'achat déclaré par une personne, dans la politique de confidentialité (#4130).

Textes acceptés mot pour mot par Philippe le 26/12/2026 ; ils disent ce que le code fait
(`utils/arrivee_declaree`, `utils/purge_arrivees`) : changer l'un change l'autre. La durée se
compose de la constante que la purge applique.

Lu par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la migration de la politique (texte
servi). L'anglais n'est servi que relu par un juriste (`utils/textes_legaux/traductions`).
"""

from app.seed.contenus_legaux_vente import CONSERVATION_VENTES, VENTE_D_UN_LOT, duree_en_lettres
from app.utils.arrivee_declaree import CONSERVATION_ARRIVEE_JOURS


def _duree(langue: str) -> str:
    return duree_en_lettres(CONSERVATION_ARRIVEE_JOURS, langue)


#: « 2. Données collectées », après la vente d'un lot.
ARRIVEE_RECENTE = (
    "<li><strong>Arrivée récente\xa0:</strong> à la création de votre compte, vous "
    "pouvez dire si vous venez d'emménager ou d'acheter, et la date de début de votre "
    "bail ou celle de votre achat. Pour un achat, vous pouvez donner le nom de "
    "l'ancien copropriétaire. Vous pouvez aussi indiquer les biens concernés "
    "(logement, cave, place de parking) avec leur numéro, dire si vous achetez à "
    "plusieurs, donner le nom de la société propriétaire et, si vous emménagez, le "
    "nom à inscrire sur l'interphone et la boîte aux lettres. Toutes ces réponses "
    "sont facultatives\xa0: votre compte est créé sans elles, et vous pouvez les donner "
    "plus tard. Le conseil syndical et l'administrateur lisent ces réponses. Le "
    "syndic reçoit seulement le nom à inscrire sur la boîte aux lettres. Le nom de "
    "l'ancien copropriétaire sert à vérifier la vente, et n'est montré à personne "
    "d'autre. Rien n'est transféré sur votre seule déclaration.</li>"
)
ARRIVEE_RECENTE_EN = (
    "<li><strong>Recent arrival:</strong> when your account is created, you may say "
    "whether you have just moved in or bought, and the date your lease or your "
    "purchase takes or took effect. For a purchase, you may give the name of the "
    "previous co-owner. You may also state which units are concerned (home, cellar, "
    "parking space) with their number, say whether you are buying with others, give "
    "the name of the company that owns the unit and, if you are moving in, the name "
    "to put on the intercom and the letterbox. All these answers are optional: your "
    "account is created without them, and you can give them later. The co-owners' "
    "council and the administrator read these answers. The managing agent receives "
    "only the name to put on the letterbox. The name of the previous co-owner is used "
    "to check the sale and is shown to nobody else. Nothing is transferred on the "
    "strength of your statement alone.</li>"
)

#: « 5. Durée de conservation », après celle des ventes.
CONSERVATION_ARRIVEE = (
    "<li>Arrivée déclarée à l'inscription\xa0: le nom de l'ancien copropriétaire est "
    "effacé dès que la vente est enregistrée, que le lot est rattaché à votre compte "
    "ou que le compte est refusé. La date, les biens déclarés et l'achat à plusieurs "
    "sont effacés dès que le conseil syndical a traité tous les biens déclarés, ou "
    "que le compte est refusé. Dans tous les cas, ces réponses sont effacées au plus "
    f"tard {_duree('fr')} après que vous les avez données, ou avec votre compte s'il est supprimé "
    "avant\xa0; la date ne reste que dans le bail ou la vente qu'elle a servi à "
    "enregistrer. Le nom à inscrire sur l'interphone est effacé une fois la démarche "
    "d'arrivée envoyée\xa0; il reste dans le dossier de suivi de cette démarche. Le nom "
    "de la société propriétaire est gardé avec votre compte, tant qu'il existe\xa0; vous "
    "pouvez le modifier dans votre profil.</li>"
)
CONSERVATION_ARRIVEE_EN = (
    "<li>Arrival declared at sign-up: the name of the previous co-owner is erased as "
    "soon as the sale is recorded, the unit is linked to your account or the account "
    "is refused. The date, the units stated and the joint purchase are erased as soon "
    "as the co-owners' council has dealt with all the units stated, or the account is "
    f"refused. In all cases, these answers are erased at the latest {_duree('en')} after you gave "
    "them, or with your account if it is deleted earlier; the date remains only in "
    "the lease or the sale it was used to record. The name to put on the intercom is "
    "erased once the arrival request has been sent; it remains in the case that "
    "tracks that request. The name of the company that owns the unit is kept with "
    "your account for as long as it exists; you can change it in your profile.</li>"
)

#: (passage d'avant, passage servi), sous la forme du gabarit : ce que la migration pose.
PASSAGES_ARRIVEE = (
    (VENTE_D_UN_LOT, VENTE_D_UN_LOT + ARRIVEE_RECENTE),
    (CONSERVATION_VENTES, CONSERVATION_VENTES + CONSERVATION_ARRIVEE),
)

__all__ = [
    "ARRIVEE_RECENTE",
    "ARRIVEE_RECENTE_EN",
    "CONSERVATION_ARRIVEE",
    "CONSERVATION_ARRIVEE_EN",
    "PASSAGES_ARRIVEE",
]
