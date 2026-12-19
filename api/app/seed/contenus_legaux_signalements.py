"""Gabarit légal : la remontée des bugs à l'éditeur (#3736, chapeau #3731).

Un dossier de la catégorie « Bug » part, quand le service `remontee_bugs` est activé,
vers un ticket du dépôt PRIVÉ de l'éditeur, hébergé par GitHub (`utils/remontees_bug`,
spécification `specs/architecture/remontee-bugs.md` §8). La puce dit ce que
`remontees_bug.contrat.corps_du_ticket` envoie réellement, et ce qui ne part pas.

🔴 Aucune durée de conservation n'y est écrite : l'effacement du texte d'un ticket est
le lot 4 (#3735), qui n'existe pas encore. Une durée qu'aucune purge n'applique est
fictive (`standards/14` §1) : le chiffre viendra avec la purge, lu ici depuis sa
constante, et la migration de ce lot-là remplacera la dernière phrase.

Une seule rédaction, lue par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la
migration 0370 (textes déjà servis). La version anglaise vit dans
`contenus_legaux_en`, qui n'est servie que relue par un juriste (#3303).
"""

#: Elle suit la puce des notifications sur téléphone, dernière des services tiers.
SIGNALEMENTS_EDITEUR = (
    "<li><strong>Remontée des bugs à l'éditeur</strong> — service coupé par défaut, que "
    "l'administration peut activer. Lorsqu'un dossier de la catégorie «\xa0Bug\xa0» est "
    "créé, son titre et sa description, le nom de la résidence, la version du logiciel, le "
    "<strong>rôle</strong> de son auteur (résident, conseil syndical…), sa date, son lien et "
    "le nombre de ses pièces jointes sont transmis à l'<strong>éditeur du logiciel "
    "CoproFirst</strong>, qui les enregistre dans un dépôt privé hébergé par "
    "<strong>GitHub, Inc.</strong> (États-Unis), pour analyser et corriger le défaut. "
    "<strong>Ni le nom ni l'adresse de l'auteur, ni les pièces jointes</strong> ne sont "
    "transmis\xa0; la description l'est telle qu'elle a été écrite\xa0: n'y mettez pas de "
    "donnée personnelle. Ce texte reste dans le dépôt de l'éditeur jusqu'à ce qu'il "
    "l'efface\xa0; vous pouvez demander cet effacement à l'administration du site.</li>"
)

__all__ = ["SIGNALEMENTS_EDITEUR"]
