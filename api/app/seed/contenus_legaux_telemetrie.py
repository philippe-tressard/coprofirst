"""La mesure d'audience dans la politique de confidentialité : ce qu'elle collecte, et combien de temps.

Rangée hors de `contenus_legaux.py`, au plafond des fichiers (`standards/02` §6), comme le
canal d'accès (`contenus_legaux_canal`) et la base légale (`contenus_legaux_bases`) avant elle.
Le gabarit et les migrations la lisent ici. Chaque durée se compose de la constante de la purge.
"""

from app.utils.dates_fr import duree_conservation
from app.utils.erreurs_navigateur import CONSERVATION_JOURS as CONSERVATION_MESURES_JOURS
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.telemetry_aggregation import (
    RETENTION_DAILY_JOURS,
    RETENTION_EVENEMENTS_JOURS,
    RETENTION_MONTHLY_JOURS,
)


def duree_insecable(jours: int) -> str:
    """Une durée, l'espace insécable entre le nombre et l'unité."""
    return duree_conservation(jours, "\xa0", langue=LANGUE_PAR_DEFAUT)


#: La mesure d'audience, telle que le code la collecte : RATTACHÉE AU COMPTE
#: (`telemetry_event.user_id`). Portées dans le texte servi par les migrations 0246
#: et 0247.
#:
#: ⚠️ La 0246 (#1545) les avait passées « sans identifiant » en retirant la
#: colonne ; la 0247 les rétablit le même jour avec elle — le retrait supprimait
#: les statistiques par utilisateur sans l'accord de l'utilisateur du produit.
#: Le texte doit dire ce que fait le code : rattachée au compte, refusable,
#: exportable et effaçable depuis le profil.
TELEMETRIE_COLLECTE = (
    "<li><strong>Mesure d'audience interne (télémétrie) :</strong> pages et onglets "
    "consultés, rattachés à votre compte. Elle montre à l'administration du site quels écrans "
    "servent, qui utilise le site et quels comptes ne viennent plus. Elle n'alimente aucune "
    "publicité et ne quitte pas l'application. "
    "Vous pouvez la <strong>refuser</strong> et <strong>effacer</strong> votre historique "
    "depuis <em>Mon profil</em>, rubrique <em>Vos droits (RGPD)</em>.</li>"
)
#: Les erreurs vues dans le navigateur (#1631) : comptées par page, SANS
#: rattachement au compte (`utils/erreurs_navigateur`). Insérée dans le texte servi
#: par la migration 0251.
TELEMETRIE_ERREURS = (
    "<li><strong>Erreurs techniques rencontrées à l'écran\xa0:</strong> le type d'erreur et la "
    "page où elle survient, comptés par jour <strong>sans rattachement à votre compte</strong> "
    f"et conservés {duree_insecable(CONSERVATION_MESURES_JOURS)}. Ils servent à corriger les pannes que personne ne signale. "
    "Votre refus de la mesure d'audience les coupe aussi.</li>"
)
#: Les durées d'affichage des écrans (#1632) : par page, SANS rattachement au
#: compte (`utils/mesures_affichage`). Insérée dans le texte servi par la migration
#: 0252 ; la 0282 y a ajouté l'affichage des données (#1846).
TELEMETRIE_PERFORMANCE = (
    "<li><strong>Durées d'affichage des écrans\xa0:</strong> le temps d'ouverture du site, "
    "de passage d'un écran à l'autre et d'affichage de ses données, par page, mesurés dans "
    "votre navigateur "
    "<strong>sans rattachement à votre compte</strong> et conservés "
    f"{duree_insecable(CONSERVATION_MESURES_JOURS)}. Elles servent "
    "à savoir quels écrans sont lents. Votre refus de la mesure d'audience les coupe aussi.</li>"
)
#: Les arrivées par notification (#1634) : le canal (et le modèle d'un courriel)
#: lu dans le lien, joint à la vue de page — donc RATTACHÉ AU COMPTE comme elle.
#: Insérée dans le texte servi par la migration 0262, juste après
#: `TELEMETRIE_PERFORMANCE` ; la migration 0336 la lit.
TELEMETRIE_ARRIVEES = (
    "<li><strong>Notification qui vous amène\xa0:</strong> quand vous ouvrez le site depuis un "
    "courriel ou depuis le groupe WhatsApp de la résidence, le lien porte ce canal — et, pour "
    "un courriel, son type —, jamais votre adresse ni votre identité. Il est joint à la page "
    "consultée, comme le reste de la mesure d'audience rattachée à votre compte, et conservé "
    f"{duree_insecable(RETENTION_EVENEMENTS_JOURS)}. Il sert à savoir quelles notifications font venir. Votre refus de la mesure "
    "d'audience le coupe aussi.</li>"
)
#: Les gestes aboutis (#1633) : ouvertures et envois des formulaires, comptés par
#: jour SANS rattachement au compte (`utils/gestes_formulaire`). Insérée dans le
#: texte servi par la migration 0261, juste après `TELEMETRIE_PERFORMANCE`.
TELEMETRIE_GESTES = (
    "<li><strong>Formulaires ouverts et envoyés\xa0:</strong> pour quelques formulaires (créer "
    "un dossier, répondre, voter, déposer un document), le nombre de fois où ils sont ouverts "
    "puis envoyés, compté par jour <strong>sans rattachement à votre compte</strong> et sans "
    f"rien de ce que vous y saisissez, conservé {duree_insecable(CONSERVATION_MESURES_JOURS)}. Il sert à repérer les formulaires "
    "qui découragent. Votre refus de la mesure d'audience le coupe aussi.</li>"
)
#: La conservation, telle que le code la pratique. Jusqu'au 03/10/2026, après
#: les 30 jours d'évènements détaillés il ne restait que des agrégats sans
#: compte ; depuis la 0254, le seul fait « ce compte est venu ce mois-là »
#: (`PresenceMensuelle`) est gardé 12 mois, pour que la vue Année de
#: « Qui vient » existe. Le texte le dit depuis la migration 0254. Les durées sont
#: celles des purges de `utils/telemetry_aggregation` : la présence mensuelle et les
#: agrégats par jour partagent `RETENTION_DAILY_JOURS`.
TELEMETRIE_CONSERVATION = (
    "<li>Mesure d'audience\xa0: événements détaillés "
    f"<strong>{duree_insecable(RETENTION_EVENEMENTS_JOURS)}</strong>\xa0; ensuite, "
    f"pendant <strong>{duree_insecable(RETENTION_DAILY_JOURS)}</strong>, seulement les mois où "
    "votre compte est venu — ni page, ni heure —, et des agrégats sans compte, par jour "
    f"pendant {duree_insecable(RETENTION_DAILY_JOURS)} et par mois pendant "
    f"{duree_insecable(RETENTION_MONTHLY_JOURS)}. L'effacement demandé depuis votre profil est immédiat et porte sur "
    "le tout.</li>"
)
#: Le jour de la dernière visite (#1629) : `DerniereVisite`, un jour par compte,
#: pour repérer les comptes qui ne viennent plus, purgé avec les agrégats par jour.
#: Insérée dans le texte servi par la migration 0260, juste après
#: `TELEMETRIE_CONSERVATION`.
TELEMETRIE_DERNIERE_VISITE = (
    "<li>Jour de votre dernière visite\xa0: <strong>un seul jour</strong>, ni page ni heure, "
    "pour repérer les comptes qui ne viennent plus\xa0; effacé après "
    f"<strong>{duree_conservation(RETENTION_DAILY_JOURS, langue=LANGUE_PAR_DEFAUT)}</strong> "
    "sans visite. Il n'est pas tenu si vous refusez la mesure d'audience, et l'effacement "
    "demandé depuis votre profil l'emporte aussi.</li>"
)
