"""La puce « Connexion par Google ou Apple » de la politique de confidentialité (#3775).

Choisir Google ou Apple, c'est leur apprendre que l'on se connecte à ce site : ils
rejoignent les services tiers de la rubrique 4. La puce dit ce que le site demande
(`openid email`, `auth/oidc.PORTEE`), ce qu'il garde (`models/identites.IdentiteExterne`),
et ce qu'il ne garde pas.

Une seule rédaction, lue par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la
migration 0412, qui la pose à la fin de la liste — devant `FIN_DES_TIERS`, un passage que
l'éditeur d'Admin › Pages légales ne réécrit pas. La version anglaise vit dans
`contenus_legaux_en`, qui n'est servie que relue par un juriste (#3303).
"""

CONNEXION_EXTERNE = (
    "<li><strong>Connexion par Google ou Apple</strong> — proposée si l'exploitant du serveur "
    "l'a activée, jamais obligatoire. Si vous la choisissez, votre navigateur ouvre la page de "
    "<strong>Google</strong> ou d'<strong>Apple</strong>, qui apprend que vous vous connectez à "
    "ce site et à quel moment, et traite cette information selon ses propres règles. Ce site en "
    "reçoit un <strong>identifiant</strong>, qu'il garde avec votre compte ainsi que la date du "
    "lien et celle de son dernier usage\xa0; et votre <strong>adresse e-mail</strong>, qui sert "
    "seulement à remplir d'avance le formulaire d'inscription. Votre mot de passe Google ou "
    "Apple ne lui est jamais transmis, et il ne demande ni votre photo ni vos contacts. Le temps "
    "de cet aller-retour, votre navigateur garde un code technique, effacé ensuite. Vous pouvez "
    "retirer ce lien depuis votre profil\xa0; il est effacé avec votre compte.</li>"
)

#: Ce qui suit la liste des services tiers, sous la même forme dans le gabarit et dans le
#: texte repris par l'éditeur (relu sur le texte servi le 25/12/2026).
FIN_DES_TIERS = "</ul><h2>5. Durée de conservation</h2>"

__all__ = ["CONNEXION_EXTERNE", "FIN_DES_TIERS"]
