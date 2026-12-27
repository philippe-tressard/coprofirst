"""La règle de robustesse d'un mot de passe — écrite une fois.

Extraite de `routers/auth.py` le 14/08/2026 avec le bloc « mot de passe » : trois
routes l'appellent, et deux d'entre elles vivent désormais dans un autre fichier.
La laisser dans `auth.py` aurait obligé le second module à importer un nom privé
d'un router, ou — bien pire — à recopier les quatre critères.

Un critère recopié diverge : c'est exactement ce qui produirait un mot de passe
accepté à l'inscription et refusé au changement, sans que rien ne le signale.
"""

import re
from datetime import timedelta

from fastapi import HTTPException

from app.utils.mots_de_passe_courants import est_courant

#: Publiée aux apps (`contrat/constantes_clients`, #2755) : elles disent ce qui manque
#: avant l'envoi. Le site en tient une copie, `front/src/lib/mots-de-passe.ts`, comparée
#: à celle-ci par `tests/test_longueur_mot_de_passe_front.py` (#2763).
LONGUEUR_MIN_MOT_DE_PASSE = 8

#: Au-delà, un mot de passe se refuse avant toute analyse : une phrase de passe ou un
#: gestionnaire n'en approche pas, et le hachage n'en lit que le début (`jwt.BCRYPT_OCTETS`).
#: Publiée et recopiée comme la précédente.
LONGUEUR_MAX_MOT_DE_PASSE = 128

#: Le lien « mot de passe oublié » : la durée que la politique annonce (#4112).
VALIDITE_LIEN_MOT_DE_PASSE = timedelta(hours=1)

#: Le refus d'un mot de passe actuel faux — changer son mot de passe, changer son
#: adresse : la même épreuve, le même message (#2949).
MOT_DE_PASSE_INCORRECT = "Mot de passe actuel incorrect."

#: Le refus d'une adresse et d'un mot de passe qui ne vont pas ensemble — la connexion, la
#: demande du lien de secours d'une passkey (#3775) : rien ne dit lequel des deux est faux.
IDENTIFIANTS_INCORRECTS = "Email ou mot de passe incorrect."

#: Le refus d'un mot de passe qui remplit les critères et qu'on essaierait pourtant en
#: premier (`mots_de_passe_courants`). Il ne cite jamais le mot de passe.
MOT_DE_PASSE_COURANT = (
    "Ce mot de passe est trop courant : choisissez-en un que personne ne devinerait."
)


def verifier_robustesse(password: str, *, public: bool = False) -> None:
    """Le mot de passe remplit les critères, et n'est pas de ceux qu'on essaie en premier ;
    sinon, HTTPException 400. À la POSE seulement : un compte existant se connecte toujours.

    `public` : un mot de passe publié exprès, celui de l'administrateur de la démo — personne
    n'a à le deviner. Seuls les critères valent (🔒 `test_mots_de_passe_courants.py`)."""
    if len(password) > LONGUEUR_MAX_MOT_DE_PASSE:
        raise HTTPException(
            400, f"Le mot de passe ne doit pas dépasser {LONGUEUR_MAX_MOT_DE_PASSE} caractères."
        )
    errors = []
    if len(password) < LONGUEUR_MIN_MOT_DE_PASSE:
        errors.append(f"au moins {LONGUEUR_MIN_MOT_DE_PASSE} caractères")
    if not re.search(r"[A-Z]", password):
        errors.append("une lettre majuscule")
    if not re.search(r"\d", password):
        errors.append("un chiffre")
    if not re.search(r"[@$!%*?&#._\-+]", password):
        errors.append("un caractère spécial (@$!%*?&#._-+)")
    if errors:
        raise HTTPException(400, f"Le mot de passe doit contenir : {', '.join(errors)}.")
    if not public and est_courant(password):
        raise HTTPException(400, MOT_DE_PASSE_COURANT)


def _est_le_mot_de_passe(saisi: str, condense: str | None) -> bool:
    """`saisi` est-il le mot de passe de ce condensé ? Un condensé absent ou illisible
    ne reconnaît rien : il n'y a pas d'ancien mot de passe à refuser de reprendre."""
    from app.auth.jwt import verify_password

    try:
        return bool(condense) and verify_password(saisi, condense)
    except ValueError:
        return False


def poser_mot_de_passe(
    session,
    utilisateur,
    nouveau: str,
    *,
    jeton_courant: str | None = None,
    public: bool = False,
) -> int:
    """Pose un nouveau mot de passe **et** ferme les sessions qu'il ouvrait.

    🔴 Les deux portes divergeaient jusqu'au 19/09/2026 (#1027). « Mot de passe
    oublié » révoquait toutes les sessions actives ; « changer mon mot de passe »
    ne révoquait rien. Un attaquant qui détenait une session ouverte la
    conservait **sept jours** après que la victime avait changé son mot de passe
    — et la victime croyait avoir refermé la porte.

    Les deux gestes sont le même : *poser un mot de passe*. Ils s'écrivent donc
    ici une fois. C'est l'écriture la plus **stricte** qui l'emporte, et non la
    plus répandue : en sécurité, la minorité prudente gagne
    (`standards/02` §4 bis).

    :param jeton_courant: le jeton de rafraîchissement porté par la requête, s'il
        y en a un. La session qui le présente **survit** ; toutes les autres
        tombent. Sans lui — cas de la réinitialisation, où l'appelant n'est pas
        authentifié — **tout** tombe, ce qui est le comportement voulu : on
        réinitialise parce qu'on craint que quelqu'un d'autre soit entré.
    :return: le nombre de sessions révoquées.

    Les jetons d'accès du compte tombent aussi, sans geste de plus : ils portent
    l'empreinte du condensé, que le nouveau mot de passe change (#1063,
    `jwt.empreinte_du_compte`).

    Un mot de passe posé n'est plus temporaire : le drapeau `mot_de_passe_a_changer`
    tombe ici (#3019) — ailleurs, seulement dans la démo, qui ferme le changement de
    mot de passe (`demo/administrateur.fixer_mot_de_passe`).
    """
    from app.auth.jetons_rafraichissement import revoquer_sessions
    from app.auth.jwt import hash_password

    verifier_robustesse(nouveau, public=public)
    #  Un mot de passe TEMPORAIRE (#3019) ne se repose pas tel quel : lu dans un journal,
    #  il resterait valide, drapeau levé.
    if utilisateur.mot_de_passe_a_changer and _est_le_mot_de_passe(
        nouveau, utilisateur.hashed_password
    ):
        raise HTTPException(400, "Choisissez un mot de passe différent du mot de passe temporaire.")
    utilisateur.hashed_password = hash_password(nouveau)
    utilisateur.mot_de_passe_a_changer = False
    #  Une révocation SANS `remplace_le` : l'ancien jeton de l'autre appareil,
    #  s'il revient, est une session fermée, pas un vol (27/09/2026).
    revoquees = revoquer_sessions(session, utilisateur.id, sauf=jeton_courant)
    session.add(utilisateur)
    return revoquees
