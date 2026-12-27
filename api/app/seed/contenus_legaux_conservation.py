"""La rubrique du gabarit légal sur la CONSERVATION des affaires (#2014).

Une affaire close perd ses auteurs et ses pièces jointes à l'échéance de sa
catégorie (`utils/conservation_affaires.DUREES`) ; les pièces jointes partent dans
une archive que le responsable du site garde hors ligne. La politique doit le dire
— mais **seulement quand la case est cochée** (`SERVICE_CONSERVATION`, coupée à la
livraison) : tant que rien n'est appliqué, annoncer ces durées les rendrait
fictives (`standards/14`, spec §11 arbitrage 1).

Elle n'entre donc PAS dans `DEFAULT_LEGAL` : `utils/conservation_politique` l'insère
au moment où l'administrateur coche la case. Les durées et leur fondement se lisent
dans `DUREES`, jamais recopiés ici — la phrase ne peut pas diverger de la règle.

⚠️ **Projet, à faire relire**, comme les autres rubriques : un choix d'ingénierie,
pas un avis juridique ; les fondements des durées sont à valider avec le syndic.
"""

from app.config import Settings
from app.utils.conservation_affaires import TYPES
from app.utils.dates_fr import duree_conservation
from app.utils.langue import LANGUE_PAR_DEFAUT


#: Comment la phrase nomme chaque type — le nombre d'années, lui, vient de `TYPES`.
_EN_CLAIR = {
    "breves": "les actualités et questions",
    "entretien": "les pannes et l’entretien",
    "travaux": "les travaux et sinistres",
}


def _duree(type_conservation) -> str:
    return f"{type_conservation.exercices} ans pour {_EN_CLAIR[type_conservation.code]}"


#: Les années de garde, sur le poste, des photos et documents retirés (#3802, arbitré le
#: 21/12/2026) — le chiffre qu'applique `scripts/lib/lib-export-hors-site.sh`
#: (`CONSERVATION_AFFAIRES_ANS`) : 🔒 `test_conservation_politique.py` les tient égaux.
CONSERVATION_HORS_LIGNE_ANS = 5
#: La fin de cette garde, en puce À PART, après l'entrée des dossiers : l'entrée garde sa
#: rédaction d'avant, que l'image précédente reconnaît encore (`politique_annonce`) — un
#: retour arrière ne la croit pas absente et ne la colle pas une seconde fois (#1757).
HORS_LIGNE = (
    "<li>Photos et documents retirés des dossiers, mis de côté hors ligne\xa0: supprimés "
    f"par le responsable du site <strong>{CONSERVATION_HORS_LIGNE_ANS}\xa0ans</strong> "
    "après leur mise de côté.</li>"
)

#: L'entrée de la section « Durée de conservation » — en langage courant, la rigueur
#: (exercices, fondements) se lit dans `DUREES` et à l'écran d'administration.
ENTREE_DOSSIERS = (
    "<li><strong>Dossiers (pannes, travaux, questions…)</strong>\xa0: quand un dossier est "
    "terminé, nous le gardons un certain temps, puis nous retirons les photos et documents "
    "joints ainsi que le nom des personnes concernées. Le texte du dossier reste. Les durées, "
    "comptées en années civiles complètes après l’année de clôture\xa0: "
    + ", ".join(_duree(t) for t in sorted(TYPES, key=lambda t: t.exercices))
    + ". Les photos et documents retirés sont mis de côté hors ligne par le responsable du "
    "site. Pour faire retirer un passage ou une photo qui vous identifie, écrivez à l’adresse "
    "de contact du site.</li>"
)
#: La fin de l'entrée, à laquelle la migration accroche la puce de la garde : l'éditeur
#: réécrit le début (`</strong> : ` sans espace insécable), pas cette phrase.
ANCRE_GARDE = ENTREE_DOSSIERS[ENTREE_DOSSIERS.index("Pour faire retirer") :]
#: Ce que l'administration annonce en cochant la conservation : l'entrée, puis sa garde.
CONSERVATION_AFFAIRES = ENTREE_DOSSIERS + HORS_LIGNE

#: La durée des jetons de rafraîchissement, composée du réglage qui l'applique (#2959).
#: ⚠️ Son DÉFAUT : une installation peut la changer (`REFRESH_TOKEN_EXPIRE_DAYS`), et le
#: gabarit, commun à toutes, ne lit pas la valeur servie — il ne recopie plus de chiffre.
JETONS_RAFRAICHISSEMENT = (
    "<li>Tokens de rafraîchissement\xa0: "
    + duree_conservation(
        Settings.model_fields["refresh_token_expire_days"].default, langue=LANGUE_PAR_DEFAUT
    )
    + " glissants.</li>"
)
JETONS_RAFRAICHISSEMENT_EN = (
    "<li>Refresh tokens: "
    + duree_conservation(Settings.model_fields["refresh_token_expire_days"].default, " ", "en")
    + " rolling.</li>"
)

#: Le code qui connecte l'app depuis le navigateur (#3905, `auth/remise_app`) : ce que le site
#: en garde, et jusqu'à quand. « Le lendemain » est tenu par la purge quotidienne (#4107).
CODE_CONNEXION_APP = (
    "<li>Code qui connecte l'application depuis le navigateur\xa0: il sert une seule fois, "
    "pendant une minute. Le site ne garde pas le code lui-même, seulement des empreintes et des "
    "dates rattachées à votre compte, pour reconnaître un code volé. Elles sont effacées au plus "
    "tard le lendemain, ou avec votre compte.</li>"
)
CODE_CONNEXION_APP_EN = (
    "<li>Code that signs the app in from the browser: it works only once, within one minute. The "
    "site does not keep the code itself, only digital fingerprints (hashes) and dates linked to "
    "your account, to recognise a stolen code. They are erased by the next day at the latest, or "
    "with your account.</li>"
)

#: L'entrée devant laquelle elle s'insère — telle que le gabarit la porte.
AVANT_CONSERVATION = JETONS_RAFRAICHISSEMENT
