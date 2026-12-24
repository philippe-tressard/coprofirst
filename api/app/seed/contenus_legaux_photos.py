"""Les photos dans la politique de confidentialité : celles qu'on dépose, celles des sous-sols.

`PHOTOS_SOUS_SOLS` (#3856) : le conseil peut illustrer le plan des lots de photos des
sous-sols, où une plaque d'immatriculation — une donnée personnelle — peut se lire. Texte
accepté mot pour mot par Philippe le 24/12/2026. Il dit ce que le code fait : lecture au
conseil et à l'administration (`utils/visibility/fichiers`), aucun floutage, aucune durée
automatique, le retrait qui supprime le fichier (`utils/plan/photos`). Changer l'un change
l'autre.

Lu par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la migration 0410 (texte servi).
La version anglaise vit dans `contenus_legaux_en`, servie seulement relue par un juriste.
"""

PHOTOS_PIECES_JOINTES = (
    "<li><strong>Photos et pièces jointes\xa0:</strong> images et documents que vous déposez "
    "sur un ticket, une actualité, une annonce ou un contrat. Les métadonnées de prise de vue "
    "(EXIF, dont la géolocalisation) sont <strong>retirées</strong> au téléversement.</li>"
)
PHOTOS_SOUS_SOLS = (
    "<li><strong>Photos des sous-sols\xa0:</strong> le conseil syndical peut déposer des photos "
    "des sous-sols et de leurs places sur le plan des lots. Seuls le conseil syndical et "
    "l'administration les voient. Elles sont prises en évitant les plaques d'immatriculation "
    "et les personnes, mais ne sont pas floutées. Elles sont conservées jusqu'à leur retrait "
    "par le conseil syndical, qui supprime le fichier. Vous pouvez demander le retrait d'une "
    "photo où figure votre véhicule ou votre personne en écrivant à l'adresse indiquée au "
    "point\xa01.</li>"
)

__all__ = ["PHOTOS_PIECES_JOINTES", "PHOTOS_SOUS_SOLS"]
