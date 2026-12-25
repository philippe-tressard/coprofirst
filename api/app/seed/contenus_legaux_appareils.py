"""La puce « Montre et télévision reliées à votre compte » de la politique (#4073).

Un appareil relié lit le compte par un accès à lui (`auth/jetons_appareil.PORTEES`), que la
politique ne disait pas. Les durées se lisent dans cette table ; ce que chacun lit s'y
confronte par `tests/test_politique_appareils_relies.py`.

Une seule rédaction, lue par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la
migration 0417 (texte servi). La version anglaise, lue par `contenus_legaux_en`, n'est
servie que relue par un juriste (#3303).
"""

from app.auth.jetons_appareil import PORTEES

DUREE_MONTRE_JOURS = PORTEES["montre"].duree.days
DUREE_TELEVISION_JOURS = PORTEES["tv"].duree.days

APPAREILS_RELIES = (
    "<li><strong>Montre et télévision reliées à votre compte\xa0:</strong> si vous en reliez "
    "une, ce site lui donne un accès qui lui est propre, pour lire et non pour écrire à votre "
    "place. La montre lit vos notifications\xa0; la télévision lit vos notifications, le Fil et "
    "la Communauté, que toute personne devant l'écran peut voir. Le site garde le type de la "
    "montre ou le nom que vous donnez à la télévision, une empreinte de cet accès et les dates "
    "de sa création et de sa fin\xa0; pour la télévision, il garde aussi la date de sa dernière "
    "lecture, affichée dans votre profil. L'accès d'une montre cesse au bout de "
    f"{DUREE_MONTRE_JOURS}\xa0jours si votre téléphone ne le renouvelle pas, celui d'une "
    f"télévision après {DUREE_TELEVISION_JOURS}\xa0jours sans lecture. "
    "Il est effacé quand vous retirez l'appareil et à la suppression de votre "
    "compte\xa0; il cesse aussi de servir si vous changez de mot de passe.</li>"
)

APPAREILS_RELIES_EN = (
    "<li><strong>Watch and television linked to your account:</strong> if you link one, this "
    "site gives it an access of its own, to read and not to write on your behalf. The watch "
    "reads your notifications; the television reads your notifications, the Feed and the "
    "Community, which anyone in front of the screen can see. The site keeps the type of watch "
    "or the name you give the television, a fingerprint of this access and the dates of its "
    "creation and its end; for the television, it also keeps the date of its last reading, "
    f"shown in your profile. A watch's access ends after {DUREE_MONTRE_JOURS}\xa0days if your "
    f"phone does not renew it, a television's after {DUREE_TELEVISION_JOURS}\xa0days without "
    "reading. It is erased when you remove the "
    "device and when your account is deleted; it also stops working if you change your "
    "password.</li>"
)

__all__ = ["APPAREILS_RELIES", "APPAREILS_RELIES_EN"]
