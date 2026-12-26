"""Les durées que la purge appliquait sans que la politique les dise (#4112).

Trois puces, composées des constantes qui les appliquent. Ce qu'elles affirment est lu dans le
code par `tests/test_politique_durees_annoncees.py`.

⚠️ Aucune promesse sur le CONTENU du compte rendu des tâches ni du résultat d'un envoi : ce
sont des textes libres (constats des scripts, erreur rendue par le service), que rien ne
borne. Le journal de l'assistant, lui, n'a aucune colonne qui désigne quelqu'un.
"""

from __future__ import annotations

from datetime import timedelta

from app.utils.dates_fr import duree_conservation
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.llm_journal import CONSERVATION_MOIS
from app.utils.maintenance import CONSERVATION_HISTORIQUE_JOURS
from app.utils.mots_de_passe import VALIDITE_LIEN_MOT_DE_PASSE
from app.utils.verification_adresse import VALIDITE_VERIFICATION_EMAIL
from app.utils.whatsapp_scheduler import DUREE_VERROU, ENVOIS_GARDES


def _h(duree: timedelta) -> int:
    return int(duree.total_seconds() // 3600)


#: Une entrée par puce : la migration les pose sous la forme du texte servi, une à une.
DUREES_ANNONCEES = (
    "<li>Liens envoyés par courriel pour choisir un nouveau mot de passe ou confirmer une "
    f"adresse\xa0: ils servent une seule fois, pendant {_h(VALIDITE_LIEN_MOT_DE_PASSE)}\xa0heure "
    f"pour le mot de passe et {_h(VALIDITE_VERIFICATION_EMAIL)}\xa0heures pour l'adresse. Le site "
    "n'en garde qu'une empreinte, rattachée à votre compte, et la nouvelle adresse si vous en "
    "changez. Tout est effacé au plus tard le lendemain de leur usage ou de leur échéance.</li>",
    "<li>Messages diffusés au groupe de la résidence\xa0: le site garde le titre, le texte, la "
    f"date et le résultat de l'envoi des {ENVOIS_GARDES}\xa0derniers. Un message programmé y reste "
    f"{_h(DUREE_VERROU)}\xa0heures, même au-delà des {ENVOIS_GARDES}, pour ne pas partir deux fois. "
    "Les autres sont effacés au plus tard le lendemain.</li>",
    "<li>Suivi technique du site\xa0: les appels à l'assistant de rédaction sont dénombrés sans "
    f"votre nom, votre compte ni votre texte\xa0; ces chiffres sont gardés {CONSERVATION_MOIS}\xa0mois "
    "au plus. Le compte rendu des tâches automatiques est gardé "
    f"{duree_conservation(CONSERVATION_HISTORIQUE_JOURS, chr(160), LANGUE_PAR_DEFAUT)} au plus.</li>",
)

DUREES_ANNONCEES_EN = (
    "<li>Links sent by e-mail to choose a new password or confirm an address: they work only "
    f"once, within {_h(VALIDITE_LIEN_MOT_DE_PASSE)}\xa0hour for the password and "
    f"{_h(VALIDITE_VERIFICATION_EMAIL)}\xa0hours for the address. The site keeps only a "
    "digital fingerprint (hash) of them, linked to your account, and the new address if you are changing it. "
    "Everything is erased no later than the day after they are used or expire.</li>"
    "<li>Messages sent to the residence's group: the site keeps the title, the text, the date "
    f"and the sending result of the {ENVOIS_GARDES}\xa0most recent. A scheduled message stays for "
    f"{_h(DUREE_VERROU)}\xa0hours, even beyond those {ENVOIS_GARDES}, so that it is not sent twice. "
    "The others are erased by the next day at the latest.</li>"
    "<li>Technical monitoring of the site: calls to the writing assistant are counted without "
    f"your name, your account or your text; these figures are kept for {CONSERVATION_MOIS}\xa0months "
    "at most. The report of the automatic tasks is kept for "
    f"{duree_conservation(CONSERVATION_HISTORIQUE_JOURS, chr(160), 'en')} at most.</li>"
)
