"""Les durées arbitrées le 21/12/2026, dans la politique (#3803, migration 0388).

Cinq puces de « 5. Durée de conservation », après la personne extérieure : les
réponses du syndic aux relances (que la politique ne déclarait pas), le nom et
l'adresse d'un versement de courriel, les délégations terminées, le contact des
présents à un point du conseil, les noms des tableaux importés. Chaque durée se
compose de la constante qui l'applique (`utils/conservation_donnees`), jamais en clair.

L'anglais suit le français ; il n'est servi que relu
(`utils/textes_legaux/traductions`). Termes : `utils/glossaire`.
"""

from app.utils.conservation_donnees import (
    CONSERVATION_DELEGATIONS_JOURS,
    CONSERVATION_NOMS_IMPORT_JOURS,
    CONSERVATION_RELANCES_JOURS,
    CONSERVATION_VERSEMENTS_JOURS,
)
from app.utils.dates_fr import duree_conservation


def duree_annoncee(jours: int, langue: str) -> str:
    """Une durée de la constante qui l'applique, l'espace insécable avant l'unité."""
    return duree_conservation(jours, "\xa0", langue)


CONSERVATION_DONNEES = (
    "<li>Réponses du syndic aux relances du conseil syndical (adresse de l'expéditeur et "
    "texte de la réponse)\xa0: lues par le conseil syndical sous la relance qui les a "
    f"provoquées, conservées <strong>{duree_annoncee(CONSERVATION_RELANCES_JOURS, 'fr')}</strong> après "
    "l'envoi de la relance, puis <strong>supprimées automatiquement</strong> avec elle.</li>"
    "<li>Courriels transférés et versés dans un dossier\xa0: le nom et l'adresse de leur "
    "premier auteur, gardés tant que le versement peut être défait, sont effacés dès qu'il est "
    f"validé, et au plus tard <strong>{duree_annoncee(CONSERVATION_VERSEMENTS_JOURS, 'fr')}</strong> après "
    "lui.</li>"
    "<li>Délégations à un aidant\xa0: le motif est effacé dès que la délégation prend fin "
    "(révocation, ou date de fin passée)\xa0; la délégation est <strong>supprimée "
    f"automatiquement {duree_annoncee(CONSERVATION_DELEGATIONS_JOURS, 'fr')}</strong> après sa fin.</li>"
    "<li>Personnes présentes à un point du conseil syndical avec le syndic (téléphone et "
    "courriel)\xa0: ils servent seulement à envoyer le lien qui valide le compte rendu, et "
    "sont <strong>effacés dès sa validation</strong>. Le nom, l'entreprise et la fonction "
    "restent dans le compte rendu.</li>"
    "<li>Noms des tableaux importés par l'administrateur (lots, badges, télécommandes de "
    "parking)\xa0: ils servent à rattacher chaque ligne au compte de la personne qui "
    f"s'inscrit, et sont <strong>effacés {duree_annoncee(CONSERVATION_NOMS_IMPORT_JOURS, 'fr')}</strong> "
    "après l'import.</li>"
)

CONSERVATION_DONNEES_EN = (
    "<li>The managing agent's replies to the co-owners' council's reminders (sender's address "
    "and text of the reply): read by the co-owners' council under the reminder that "
    f"prompted them, kept <strong>{duree_annoncee(CONSERVATION_RELANCES_JOURS, 'en')}</strong> after the "
    "reminder was sent, then <strong>deleted automatically</strong> with it.</li>"
    "<li>Forwarded e-mails filed in a case: the case may keep the name of their first author, "
    "and their address; those noted in the forwarding record are erased as soon as the filing is confirmed, "
    "and at "
    f"the latest <strong>{duree_annoncee(CONSERVATION_VERSEMENTS_JOURS, 'en')}</strong> after the "
    "e-mails were filed.</li>"
    "<li>Delegations to a carer: the reason is erased as soon as the delegation ends "
    "(revoked, or end date passed); the delegation is <strong>deleted automatically "
    f"{duree_annoncee(CONSERVATION_DELEGATIONS_JOURS, 'en')}</strong> after its end.</li>"
    "<li>People present at a meeting between the co-owners' council and the managing agent "
    "(telephone and e-mail): these details are used only to send the link that confirms the "
    "minutes, and are <strong>erased as soon as the minutes are confirmed</strong>. The name, "
    "company and position "
    "remain in the minutes.</li>"
    "<li>Names in the spreadsheets imported by the administrator (units, access fobs, car "
    "park remotes): they are used to link each row to the account of the person who signs up, "
    f"and are <strong>erased {duree_annoncee(CONSERVATION_NOMS_IMPORT_JOURS, 'en')}</strong> after the "
    "import.</li>"
)

__all__ = ["CONSERVATION_DONNEES", "CONSERVATION_DONNEES_EN"]
