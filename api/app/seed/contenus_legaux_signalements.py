"""Gabarit légal : la remontée des bugs à l'éditeur (#3736, chapeau #3731).

Un dossier de la catégorie « Bug » part, quand le service `remontee_bugs` est activé,
vers un ticket du dépôt PRIVÉ de l'éditeur, hébergé par GitHub (`utils/remontees_bug`,
spécification `specs/architecture/remontee-bugs.md` §8). La puce dit ce que
`remontees_bug.contrat.corps_du_ticket` envoie réellement, et ce qui ne part pas.

La durée de conservation est celle que la purge applique : le workflow du dépôt privé
supprime un ticket `remontees_bug.contrat.CONSERVATION_JOURS` jours après sa création
(`infra/signalements/purge-signalements.yml`) — une suppression, car une modification
laisse l'ancien texte dans l'historique du ticket. Les avis déjà reçus par courriel par
l'éditeur ne sont pas à sa portée : la puce dit « supprimé du dépôt », rien de plus.

`SIGNALEMENTS_EDITEUR_ANCIEN`, la rédaction de la v4.2 sans durée, reste pour la
migration 0371 qui la remplace dans le texte servi ; `SIGNALEMENTS_EDITEUR_V43`, sans le
dialogue, pour la migration 0374. Une seule rédaction en cours, lue par
`contenus_legaux.DEFAULT_LEGAL` (bases neuves) et par les migrations 0370, 0371, 0374 et celle de #3799. La version anglaise vit dans
`contenus_legaux_en`, qui n'est servie que relue par un juriste (#3303).
"""

from app.utils.dates_fr import duree_conservation
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.remontees_bug.contrat import CONSERVATION_JOURS

_INSECABLE = "\xa0"

#: La rédaction de la v4.2 (0370) : sans durée, puisqu'aucune purge n'existait.
SIGNALEMENTS_EDITEUR_ANCIEN = (
    "<li><strong>Remontée des bugs à l'éditeur</strong> — service coupé par défaut, que "
    "l'administration peut activer. Lorsqu'un dossier de la catégorie «\xa0Bug\xa0» est "
    "créé, son titre et sa description, le nom de la résidence, la version du logiciel, le "
    "<strong>rôle</strong> de son auteur (résident, conseil syndical…), sa date, son lien et "
    "le nombre de ses pièces jointes sont transmis à l'<strong>éditeur du logiciel "
    "CoproFirst</strong>, qui les enregistre dans un dépôt privé hébergé par "
    "<strong>GitHub, Inc.</strong> (États-Unis), pour analyser et corriger le défaut. "
    "<strong>Ni le nom ni l'adresse de l'auteur, ni les pièces jointes</strong> ne sont "
    "transmis\xa0; la description l'est telle qu'elle a été écrite\xa0: n'y mettez pas de "
    "donnée personnelle. Ce texte reste dans le dépôt de l'éditeur jusqu'à ce qu'il "
    "l'efface\xa0; vous pouvez demander cet effacement à l'administration du site.</li>"
)
#: La rédaction de la v4.3 (0371) : la durée, sans le dialogue avec l'auteur.
SIGNALEMENTS_EDITEUR_V43 = SIGNALEMENTS_EDITEUR_ANCIEN.replace(
    "Ce texte reste dans le dépôt de l'éditeur jusqu'à ce qu'il l'efface\xa0; vous pouvez "
    "demander cet effacement à l'administration du site.",
    "Le signalement est <strong>supprimé du dépôt "
    f"{duree_conservation(CONSERVATION_JOURS, _INSECABLE, langue=LANGUE_PAR_DEFAUT)} après sa création</strong>, ou "
    "plus tôt à votre demande auprès de l'administration du site.",
)
#: La rédaction de la v4.5 (0374) : le dialogue (#3732, `remontees_bug.dialogue`), qui
#: relaie au dépôt les réponses de l'auteur.
SIGNALEMENTS_EDITEUR_V45 = SIGNALEMENTS_EDITEUR_V43.replace(
    "n'y mettez pas de donnée personnelle. ",
    "n'y mettez pas de donnée personnelle. L'éditeur peut vous poser une question dans le "
    "dossier\xa0; <strong>les réponses que vous y écrivez</strong> lui sont transmises de "
    "la même façon, sans votre nom. ",
)

#: #3799 : le robot de tri de l'éditeur (`api/scripts/trier_signalement.py`, workflow
#: `infra/signalements/tri-signalements.yml`) fait lire chaque ticket du dépôt — le texte
#: transmis et les réponses — par `claude -p`, chez Anthropic, essai à blanc compris. La
#: phrase suit celle de la finalité ; aucune durée n'est affirmée chez Anthropic.
ANCRE_TRI = "pour analyser et corriger le défaut."
TRI_PAR_L_EDITEUR = (
    " Pour trier les signalements reçus, l'éditeur fait lire chacun d'eux, réponses "
    "comprises, par un modèle de langage d'<strong>Anthropic PBC</strong> (États-Unis), "
    "distinct de l'assistant de rédaction de la copropriété\xa0; Anthropic traite ce texte "
    "selon ses propres conditions."
)
#: Elle suit la puce des notifications sur téléphone, dernière des services tiers.
SIGNALEMENTS_EDITEUR = SIGNALEMENTS_EDITEUR_V45.replace(ANCRE_TRI, ANCRE_TRI + TRI_PAR_L_EDITEUR)

__all__ = [
    "ANCRE_TRI",
    "SIGNALEMENTS_EDITEUR",
    "SIGNALEMENTS_EDITEUR_ANCIEN",
    "SIGNALEMENTS_EDITEUR_V43",
    "SIGNALEMENTS_EDITEUR_V45",
    "TRI_PAR_L_EDITEUR",
]
