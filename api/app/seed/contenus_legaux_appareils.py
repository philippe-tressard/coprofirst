"""La puce « Montre et télévision reliées à votre compte » de la politique (#4073).

Un appareil relié lit le compte par un accès à lui (`auth/jetons_appareil.PORTEES`), que la
politique ne disait pas. Les durées se lisent dans cette table ; ce que chacun lit s'y
confronte par `tests/test_politique_appareils_relies.py`.

Une seule rédaction, lue par `contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la
migration 0419 (texte servi). La version anglaise, lue par `contenus_legaux_en`, n'est
servie que relue (#3303).
"""

from app.auth.jetons_appareil import PORTEES

DUREE_MONTRE_JOURS = PORTEES["montre"].duree.days
DUREE_TELEVISION_JOURS = PORTEES["tv"].duree.days

#: Ce que `empreinte_compte` est, en mots simples : le condensé du mot de passe, haché avec la
#: clé du serveur (`auth/jwt.empreinte_secret`). La même formule partout où elle se garde, ici
#: et sur le site du produit (coprofirst-site#329, #330). Une télévision n'en a pas.
SECONDE_EMPREINTE = "une autre qui change avec votre mot de passe sans permettre de le retrouver"
SECONDE_EMPREINTE_EN = (
    "another that changes with your password but does not allow it to be recovered"
)

#: Ce qui efface tous les accès du compte (`jetons_rafraichissement.revoquer_sessions`) : un
#: mot de passe posé, une passkey ou un compte externe retiré, un jeton échangé qui revient.
#: Des exemples, pas une liste : elle s'allonge avec les moyens d'entrer. Même formule partout.
SESSIONS_FERMEES = (
    "quand vos sessions sont fermées par sécurité (par exemple après un changement de mot de "
    "passe ou le retrait d'une passkey)"
)
SESSIONS_FERMEES_EN = (
    "when your sessions are closed for security (for example after a password change or the "
    "removal of a passkey)"
)

APPAREILS_RELIES = (
    "<li><strong>Montre et télévision reliées à votre compte\xa0:</strong> si vous en reliez "
    "une, ce site lui donne un accès qui lui est propre, pour lire et non pour écrire à votre "
    "place. La montre lit vos notifications\xa0; la télévision lit vos notifications, le Fil et "
    "la Communauté, avec leurs photos et documents, que toute personne devant l'écran peut "
    "voir. Pour une montre, le site garde "
    f"son type, une empreinte de cet accès, {SECONDE_EMPREINTE}, et les dates de sa création et "
    "de sa fin. Pour une télévision, il garde le nom que vous lui donnez, une empreinte de cet "
    "accès, et les dates de sa création, de sa fin et de sa dernière lecture, que montre votre "
    f"profil. L'accès d'une montre cesse au bout de {DUREE_MONTRE_JOURS}\xa0jours si votre "
    "téléphone ne le renouvelle pas, celui d'une télévision après "
    f"{DUREE_TELEVISION_JOURS}\xa0jours sans lecture\xa0; il est ensuite effacé. Il est aussi "
    f"effacé {SESSIONS_FERMEES} et quand votre compte est supprimé. "
    "L'application retire l'accès de la montre quand vous vous déconnectez du téléphone\xa0; la "
    "télévision, elle, reste reliée\xa0: vous la retirez depuis votre profil.</li>"
)

APPAREILS_RELIES_EN = (
    "<li><strong>Watch and television linked to your account:</strong> if you link one, this "
    "site gives it an access of its own, to read and not to write on your behalf. The watch "
    "reads your notifications; the television reads your notifications, the Feed and the "
    "Community, with their photos and documents, which anyone in front of the screen can see. "
    f"For a watch, the site keeps its type, a digital fingerprint (hash) of this access, {SECONDE_EMPREINTE_EN}, and the dates of its creation "
    "and end. For a television, it keeps the name you give it, a digital fingerprint (hash) of this access, "
    "and the dates of its creation, its end and its last read access, which your profile shows. A "
    f"watch's access ends after {DUREE_MONTRE_JOURS}\xa0days if your phone does not renew it, a "
    f"television's after {DUREE_TELEVISION_JOURS}\xa0days without any read access; it is then erased. It "
    f"is also erased {SESSIONS_FERMEES_EN} and when your account is deleted. The "
    "application removes the watch's access when you log out on the phone; the television "
    "stays linked: you remove it from your profile.</li>"
)

__all__ = [
    "APPAREILS_RELIES",
    "APPAREILS_RELIES_EN",
    "SECONDE_EMPREINTE",
    "SECONDE_EMPREINTE_EN",
    "SESSIONS_FERMEES",
    "SESSIONS_FERMEES_EN",
]
