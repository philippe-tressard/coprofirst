"""La puce « Données techniques » de la politique de confidentialité, passkeys comprises (#3775).

Une passkey ajoutée au compte (`auth/passkeys`) fait garder au serveur sa clé PUBLIQUE,
le nom que la personne lui donne et la date de son dernier usage (`models/passkeys`). Ni
l'empreinte, ni le visage, ni le code ne quittent l'appareil : la puce le dit, parce que
c'est la première question qu'on se pose devant « connexion par empreinte ».

`DONNEES_TECHNIQUES_V47`, la rédaction d'avant, reste pour la migration 0379 qui la
remplace dans le texte servi. Une seule rédaction en cours, lue par
`contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par la migration. La version anglaise vit
dans `contenus_legaux_en`, qui n'est servie que relue par un juriste (#3303).
"""

#: La rédaction jusqu’à la v4.7 : jetons et date de connexion.
DONNEES_TECHNIQUES_V47 = (
    "<li><strong>Données techniques\xa0:</strong> tokens "
    "d'authentification (cookies HttpOnly), date de connexion.</li>"
)
DONNEES_TECHNIQUES = DONNEES_TECHNIQUES_V47.replace(
    "date de connexion.",
    "date de connexion\xa0; et, si vous ajoutez une <strong>passkey</strong> à votre compte, "
    "sa clé publique, le nom que vous lui donnez et la date de son dernier usage. Votre "
    "empreinte, votre visage ou le code de votre appareil <strong>ne quittent pas "
    "l'appareil</strong>\xa0: le site ne les reçoit jamais.",
)

__all__ = ["DONNEES_TECHNIQUES", "DONNEES_TECHNIQUES_V47"]
