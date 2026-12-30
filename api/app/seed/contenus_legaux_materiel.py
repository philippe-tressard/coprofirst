"""Qui a une clé ou un matériel de la copropriété, dans la politique (#4362, migration 0449).

Le conseil syndical note qui détient une clé, une tondeuse, et jusqu'à quand
(`utils/materiel`). La politique le dit trois fois : ce qui est collecté (« 2. Données
collectées », après les badges et les télécommandes), sur quelle base
(« 3. Finalités et bases légales », la gestion de la copropriété) et combien de temps
(« 5. Durée de conservation »). Les durées sont celles que `materiel/conservation` applique.

L'anglais suit le français ; il n'est servi que relu (`utils/textes_legaux/traductions`).
"""

from __future__ import annotations

from app.seed.contenus_legaux_conservation_donnees import duree_annoncee
from app.seed.contenus_legaux_personnes_exterieures import CONSERVATION_PERSONNES_EXTERIEURES
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.materiel.conservation import (
    CONSERVATION_DERNIERE_DETENTION_JOURS,
    CONSERVATION_DETENTIONS_JOURS,
)


#: Sa voisine : les badges et les télécommandes, dont les clés sont distinctes.
OBJETS_D_ACCES = (
    "<li><strong>Objets d'accès\xa0:</strong> badges Vigik et télécommandes de parking, avec leur "
    "porteur et le lot auquel ils sont rattachés.</li>"
)

#: « 2. Données collectées » — après `OBJETS_D_ACCES`.
CLES_ET_MATERIEL = (
    "<li><strong>Clés et matériel de la copropriété\xa0:</strong> le conseil syndical note qui a "
    "en main une clé ou un matériel de la copropriété (résident, entreprise ou autre personne), "
    "depuis quand et jusqu'à quand. Pour une personne sans compte, il note sa fonction, son nom "
    "et, s'ils sont donnés, son téléphone et son adresse électronique. Seuls le conseil syndical "
    "et l'administration les lisent. Une personne qui a un compte est prévenue qu'un objet lui est "
    "confié, puis que son retour est dépassé, par une notification qui ne porte que le repère de "
    "l'objet et la date de retour. Aucun nom ni aucune coordonnée ne figure dans ces "
    "notifications ni dans les journaux.</li>"
)

#: « 5. Durée de conservation » — après `CONSERVATION_PERSONNES_EXTERIEURES`.
CONSERVATION_CLES_ET_MATERIEL = (
    "<li>Clés et matériel de la copropriété\xa0: le nom de la personne qui a eu un objet en main "
    f"est effacé {duree_annoncee(CONSERVATION_DETENTIONS_JOURS, LANGUE_PAR_DEFAUT)} après son retour ou "
    "sa perte\xa0; celui de la dernière personne à l'avoir eu, "
    f"{duree_annoncee(CONSERVATION_DERNIERE_DETENTION_JOURS, LANGUE_PAR_DEFAUT)} après, pour pouvoir "
    "retrouver l'objet. Le téléphone et l'adresse électronique d'une personne sans compte sont "
    "effacés dès le retour ou la perte.</li>"
)

#: « 3. Finalités et bases légales » : la fin de la gestion de la copropriété (`bases.GESTION`).
_DETENTEURS_AVANT = "les détenteurs de badges et de télécommandes.</li>"
_DETENTEURS = (
    "les détenteurs de badges, de télécommandes, de clés et de matériel de la copropriété.</li>"
)
DETENTEURS = (_DETENTEURS_AVANT, _DETENTEURS)

#: (passage d'avant, passage servi), sous la forme du gabarit : ce que la migration pose.
PASSAGES_MATERIEL = (
    (OBJETS_D_ACCES, OBJETS_D_ACCES + CLES_ET_MATERIEL),
    DETENTEURS,
    (
        CONSERVATION_PERSONNES_EXTERIEURES,
        CONSERVATION_PERSONNES_EXTERIEURES + CONSERVATION_CLES_ET_MATERIEL,
    ),
)

CLES_ET_MATERIEL_EN = (
    "<li><strong>Keys and equipment of the co-owned building:</strong> the co-owners' council "
    "records who has a key or a piece of equipment of the co-owned building in hand (resident, "
    "company or other person), since when and until when. For a person without an account, it "
    "records their role, their name and, if given, their telephone and e-mail address. Only the "
    "co-owners' council and the administrators read them. A person with an account is told that "
    "an item has been handed over to them, then that its return is overdue, by a notification "
    "that carries only the item's tag and the return date. No name and no contact detail appears "
    "in these notifications or in the logs.</li>"
)

CONSERVATION_CLES_ET_MATERIEL_EN = (
    "<li>Keys and equipment of the co-owned building: the name of the person who had an item in "
    f"hand is deleted {duree_annoncee(CONSERVATION_DETENTIONS_JOURS, 'en')} after its return or its loss; "
    f"the name of the last person who had it, {duree_annoncee(CONSERVATION_DERNIERE_DETENTION_JOURS, 'en')} "
    "after, so that the item can be traced. The telephone and e-mail address of a person without "
    "an account are deleted as soon as the item is returned or lost.</li>"
)

DETENTEURS_EN = (
    "who holds the access fobs and car park remote controls.</li>",
    "who holds the access fobs, the car park remote controls, and the keys and equipment of the "
    "co-owned building.</li>",
)

__all__ = [
    "CLES_ET_MATERIEL",
    "CLES_ET_MATERIEL_EN",
    "CONSERVATION_CLES_ET_MATERIEL",
    "CONSERVATION_CLES_ET_MATERIEL_EN",
    "DETENTEURS",
    "DETENTEURS_EN",
    "OBJETS_D_ACCES",
    "PASSAGES_MATERIEL",
]
