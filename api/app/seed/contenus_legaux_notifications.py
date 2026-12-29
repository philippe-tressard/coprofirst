"""Ce que la politique de confidentialité dit des NOTIFICATIONS (#2495, #2535).

Deux paragraphes, écrits UNE fois : le gabarit (`contenus_legaux.DEFAULT_LEGAL`) et
les migrations qui les ont portés dans le texte servi (0329, 0330, 0342) les lisent
ici.

- `NOTIFICATIONS_PUSH` — ce qui part chez Apple ou Google (#2789) quand le service de notifications sur
  téléphone est actif (spécification `specs/architecture/notifications-push.md` §5 :
  un texte fixe, un identifiant tiré au hasard, et le niveau « urgent » d'un avis
  urgent — qui apprend à Apple qu'un avis est urgent, sans dire lequel).
- `CONSERVATION_NOTIFICATIONS` — combien de temps une notification et
  l'enregistrement d'un téléphone sont gardés. Les durées viennent des purges
  elles-mêmes : les recopier ferait mentir le texte au premier changement.
- `LECTURE_ALERTE`, `CONSERVATION_ACCES_ALERTE` — ce que le téléphone lit lui-même sur le
  site pour afficher l'alerte, et combien de temps vit l'accès qui le permet (#4053,
  `auth/jetons_avertissement`). Texte accepté mot pour mot par Philippe le 25/12/2026.
  Le gabarit sert les deux puces complétées (`…_SERVIES`, `…_SERVIE`) ; les puces
  d'avant restent telles que les migrations 0329 à 0370 les cherchent, la 0412 les complète,
  puis la 0419 (`ACCES_ALERTE_PRECISE`, #4073) et la 0421 (`DETAIL_ALERTE`, #4072).
- `ALERTE_DOSSIER` — quelles alertes partent, depuis que celle d'un dossier urgent sonne aussi
  (#4325) : la phrase, en français et en anglais, n'est écrite que là ; la 0444 la pose.

Rangés hors de `contenus_legaux.py`, qui approche des 500 lignes (`standards/02` §6),
comme la licence et l'identité avant eux.
"""

from __future__ import annotations

from app.seed.contenus_legaux_appareils import (
    SECONDE_EMPREINTE,
    SECONDE_EMPREINTE_EN,
    SESSIONS_FERMEES,
)
from app.utils.plateforme import NOM_PLATEFORME
from app.utils.purge_notifications import CONSERVATION_JOURS
from app.utils.push.appareils import ABANDON_JOURS

#: Le service tiers qui reçoit une donnée : Apple ou Google, par le relais de CoproFirst.
#:
#: 🔴 #2981 (audit du 23/11/2026) : la rédaction du 16/11 laissait croire que tout avis
#: part vers le téléphone, l'urgent avec une marque de plus. Depuis la décision du
#: 18/11/2026 (#2789), seule l'alerte d'une actualité ⚡ urgente part — et, depuis le
#: 29/12/2026 (#4325, `ALERTE_DOSSIER`), celle d'un dossier urgent
#: (`utils/push/porte.TYPE_POUSSE`), toujours au niveau urgent. L'ancienne est gardée
#: littérale : la migration la remplace dans le texte servi.
NOTIFICATIONS_PUSH_ANCIEN = (
    "<li><strong>Notifications sur téléphone (applications iOS et Android)</strong> — "
    "service coupé par défaut, que l'administration peut activer. Si vous utilisez "
    "l'application et autorisez ses notifications, votre téléphone est enregistré auprès de "
    "ce site par le <strong>jeton</strong> que lui attribue le service de notifications de "
    "son système —\xa0le service de notifications d'Apple (APNs) pour un iPhone, Firebase "
    "Cloud Messaging de Google (FCM) pour un téléphone Android\xa0— et par un identifiant "
    "tiré au hasard par "
    "l'application. Pour vous prévenir, ce site transmet ce jeton, cet identifiant et le "
    "niveau de l'avis au <strong>relais de notifications de CoproFirst</strong>, qui les "
    "transmet à ce service avec un texte fixe —\xa0«\xa0Vous avez une nouvelle "
    "notification\xa0»\xa0— et <strong>rien d'autre</strong>\xa0: ni votre nom, ni la "
    "résidence, ni le contenu de l'avis, que l'application lit ensuite sur ce site. Pour un "
    "avis urgent (fuite, ascenseur bloqué), l'envoi porte en plus un niveau «\xa0urgent\xa0», "
    "qui apprend à ce service qu'un avis est urgent, sans dire lequel. Une montre reliée au "
    "téléphone en reprend l'avis, sans rien recevoir de plus. Vous pouvez couper ces "
    "notifications dans les réglages du téléphone.</li>"
)
NOTIFICATIONS_PUSH = (
    "<li><strong>Notifications sur téléphone (applications iOS et Android)</strong> — "
    "service coupé par défaut, que l'administration peut activer. Si vous utilisez "
    "l'application et autorisez ses notifications, votre téléphone est enregistré auprès de "
    "ce site par le <strong>jeton</strong> que lui attribue le service de notifications de "
    "son système —\xa0le service de notifications d'Apple (APNs) pour un iPhone, Firebase "
    "Cloud Messaging de Google (FCM) pour un téléphone Android\xa0— et par un identifiant "
    "tiré au hasard par l'application. <strong>Seule l'alerte d'une actualité marquée "
    "urgente</strong> (fuite, ascenseur bloqué) part vers votre téléphone\xa0; tout autre "
    "avis reste dans l'application. Pour vous prévenir, ce site transmet ce jeton et cet "
    "identifiant au <strong>relais de notifications de CoproFirst</strong>, qui les "
    "transmet à ce service avec un texte fixe —\xa0«\xa0Vous avez une nouvelle "
    "notification\xa0»\xa0—, le niveau «\xa0urgent\xa0» et <strong>rien d'autre</strong>\xa0: "
    "ni votre nom, ni la résidence, ni le contenu de l'avis, que l'application lit ensuite "
    "sur ce site. Une montre reliée au téléphone en reprend l'avis, sans rien recevoir de "
    "plus. Vous pouvez couper ces notifications dans les réglages du téléphone.</li>"
)

#: La conservation, telle que les purges la pratiquent (#2535, décidée le 08/11/2026).
#: #2981 : l'enregistrement part aussi avec le compte (`push/appareils`), et le délai
#: court depuis le dernier RENOUVELLEMENT par l'application, pas depuis la dernière
#: connexion. L'ancienne rédaction reste pour la migration.
CONSERVATION_NOTIFICATIONS_ANCIEN = (
    "<li>Notifications de l'application\xa0: une notification <strong>lue</strong> est "
    f"conservée <strong>{CONSERVATION_JOURS}\xa0jours</strong> après sa création, puis "
    "<strong>supprimée automatiquement</strong>\xa0; une notification non lue reste "
    "jusqu'à ce que vous la lisiez ou la supprimiez. L'enregistrement d'un téléphone "
    "pour les notifications est retiré à la déconnexion, et après "
    f"<strong>{ABANDON_JOURS}\xa0jours</strong> sans connexion.</li>"
)
CONSERVATION_NOTIFICATIONS = CONSERVATION_NOTIFICATIONS_ANCIEN.replace(
    "est retiré à la déconnexion, et après ",
    "est retiré à la déconnexion, à la suppression du compte, et après ",
).replace(
    "\xa0jours</strong> sans connexion.</li>",
    "\xa0jours</strong> sans que l'application l'ait renouvelé.</li>",
)

#: Où chaque passage de #4053 se pose, au milieu de sa puce, et le passage.
ANCRE_LECTURE_ALERTE = (
    "ni votre nom, ni la résidence, ni le contenu de l'avis, que l'application lit ensuite "
    "sur ce site."
)
LECTURE_ALERTE = (
    " Pour afficher le titre et les premières lignes de l'alerte dans la notification, "
    "l'application les lit elle-même sur ce site, sans passer par Apple, Google ni "
    "CoproFirst, au moyen d'un accès propre à votre téléphone qui n'ouvre que la dernière "
    "alerte. Selon les réglages d'aperçu de votre téléphone, ces lignes peuvent apparaître "
    "sur l'écran verrouillé."
)
ANCRE_CONSERVATION_ACCES = "</strong> sans que l'application l'ait renouvelé."
CONSERVATION_ACCES_ALERTE = (
    " L'accès qui permet au téléphone de lire la dernière alerte disparaît avec cet "
    f"enregistrement, et au plus tard {ABANDON_JOURS}\xa0jours après sa création."
)

#: #4073 : ce que le site garde de cet accès, et ce qui l'efface. La migration 0419 passe du
#: texte de la 0412, ci-dessus, à celui-ci : (passage d'avant, passage servi).
_FIN_LECTURE = "propre à votre téléphone qui n'ouvre que la dernière alerte."
_RETRAIT = "est retiré à la déconnexion, à la suppression du compte, et après "
ACCES_ALERTE_PRECISE = (
    (
        _FIN_LECTURE,
        f"{_FIN_LECTURE} Le site garde une empreinte de cet accès, {SECONDE_EMPREINTE}, et les "
        "dates de sa création et de sa fin.",
    ),
    (
        _RETRAIT,
        f"est retiré à la déconnexion, {SESSIONS_FERMEES}, quand votre compte est désactivé ou "
        "supprimé, et après ",
    ),
    (
        CONSERVATION_ACCES_ALERTE,
        " L'accès qui permet au téléphone de lire la dernière alerte est effacé avec cet "
        f"enregistrement\xa0; il cesse de servir au plus tard {ABANDON_JOURS}\xa0jours après sa "
        "création, puis est effacé.",
    ),
)


Passages = tuple[tuple[str, str], ...]


def passer(texte: str, passages: Passages) -> str:
    for avant, servi in passages:
        texte = texte.replace(avant, servi)
    return texte


#: #4072 : ce que le téléphone lit d'une alerte (`AvertissementLu`), étiquettes comprises, et ce
#: qu'une montre peut en reprendre. La migration 0421 passe du texte de la 0419 à celui-ci.
#: Textes acceptés mot pour mot par Philippe le 25/12/2026.
DETAIL_ALERTE: Passages = (
    (
        passer(LECTURE_ALERTE, ACCES_ALERTE_PRECISE),
        " Pour afficher le détail de l'alerte dans la notification —\xa0le titre, les étiquettes "
        "(par exemple l'urgence, le lieu ou la catégorie) et le début du texte\xa0—, "
        "l'application le lit elle-même sur ce site, sans passer par Apple, Google ni "
        f"CoproFirst, au moyen d'un accès {ACCES_ALERTE_PRECISE[0][1]} Selon les réglages "
        "d'aperçu de votre téléphone, ce détail peut apparaître sur l'écran verrouillé.",
    ),
    (
        "Une montre reliée au téléphone en reprend l'avis, sans rien recevoir de plus.",
        "Une montre reliée au téléphone peut reprendre l'alerte telle que le téléphone "
        "l'affiche, avec son détail s'il y est.",
    ),
)

#: #4325 : l'alerte d'un dossier urgent sonne aussi, chez le conseil et
#: l'administration (`utils/alerte_dossier`). La migration 0444 passe du texte de la 0421 à
#: celui-ci, accepté mot pour mot par Philippe le 29/12/2026, dans les deux langues.
ALERTE_DOSSIER: Passages = (
    (
        "<strong>Seule l'alerte d'une actualité marquée urgente</strong> (fuite, ascenseur "
        "bloqué) part vers votre téléphone\xa0; tout autre avis reste dans l'application.",
        "Seules partent vers votre téléphone <strong>l'alerte d'une actualité marquée "
        "urgente</strong> (fuite, ascenseur bloqué) et, pour les membres du conseil syndical et "
        "l'administrateur, <strong>l'alerte d'un dossier urgent</strong>\xa0; tout "
        "autre avis reste dans l'application.",
    ),
)
#: La même, en anglais.
ALERTE_DOSSIER_EN = (
    "Only these alerts go to your phone: <strong>the alert for a news item marked "
    "urgent</strong> (leak, lift stuck) and, for members of the co-owners' council and the "
    "administrator, <strong>the alert for an urgent case</strong>; any "
    "other notice stays in the application."
)

NOTIFICATIONS_PUSH_SERVIES = passer(
    NOTIFICATIONS_PUSH.replace(ANCRE_LECTURE_ALERTE, ANCRE_LECTURE_ALERTE + LECTURE_ALERTE),
    ACCES_ALERTE_PRECISE + DETAIL_ALERTE + ALERTE_DOSSIER,
)
CONSERVATION_NOTIFICATIONS_SERVIE = passer(
    CONSERVATION_NOTIFICATIONS.replace(
        ANCRE_CONSERVATION_ACCES, ANCRE_CONSERVATION_ACCES + CONSERVATION_ACCES_ALERTE
    ),
    ACCES_ALERTE_PRECISE,
)


#: La puce des services tiers en anglais, lue par `contenus_legaux_en` (servie seulement relue).
NOTIFICATIONS_PUSH_EN = (
    "<li><strong>Phone notifications (iOS and Android applications)</strong> — a service "
    "off by default, which the administration can enable. If you use the application and "
    "allow its notifications, your phone is registered with this site by the "
    "<strong>token</strong> assigned to it by its system's notification service — the Apple "
    "Push Notification service (APNs) for an iPhone, Google's Firebase Cloud Messaging (FCM) "
    "for an Android phone — and by an identifier drawn at random by the application. "
    f"{ALERTE_DOSSIER_EN} To alert you, this site sends this token and this identifier to the "
    f"<strong>{NOM_PLATEFORME} notification relay</strong>, which forwards them to that service with a fixed text — “You have a new "
    "notification” —, the “urgent” level and <strong>nothing else</strong>: neither your "
    "name, nor the residence, nor the content of the notice, which the application then "
    "reads on this site. To show the detail of the alert in the notification — the title, the "
    "labels (for example the urgency, the place or the category) and the beginning of the text "
    "—, the application reads it itself from this site, without going through Apple, Google or "
    f"{NOM_PLATEFORME}, using an access specific to your phone that only opens the latest "
    f"alert. The site keeps a digital fingerprint (hash) of this access, {SECONDE_EMPREINTE_EN}, and the dates "
    "of its creation and end. Depending on your phone's preview settings, this detail may "
    "appear on the lock screen. A watch paired with the phone may repeat the alert as the phone "
    "shows it, with its detail if it is there. You can turn these notifications off in the phone's settings.</li>"
)

__all__ = [
    "passer",
    "ALERTE_DOSSIER",
    "ALERTE_DOSSIER_EN",
    "ACCES_ALERTE_PRECISE",
    "ANCRE_CONSERVATION_ACCES",
    "ANCRE_LECTURE_ALERTE",
    "CONSERVATION_ACCES_ALERTE",
    "CONSERVATION_NOTIFICATIONS",
    "CONSERVATION_NOTIFICATIONS_ANCIEN",
    "CONSERVATION_NOTIFICATIONS_SERVIE",
    "DETAIL_ALERTE",
    "LECTURE_ALERTE",
    "NOTIFICATIONS_PUSH",
    "NOTIFICATIONS_PUSH_ANCIEN",
    "NOTIFICATIONS_PUSH_EN",
    "NOTIFICATIONS_PUSH_SERVIES",
]
