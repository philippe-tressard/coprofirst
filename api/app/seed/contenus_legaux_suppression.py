"""La phrase du point 6 de la politique : ce qu'un compte fait depuis son profil (#2699).

Il y exporte et efface sa télémétrie, et, depuis #2699, y SUPPRIME
son compte (immédiat depuis le 28/12/2026, migration 0441) — en plus de la voie écrite, qui reste ouverte même sans compte.

`DROITS_DEPUIS_LE_PROFIL_ANCIEN` est la phrase d'avant, écrite ici pour que la
migration 0332 la remplace EXACTEMENT dans le texte servi (`utils/textes_livres`).
`DROITS_DEPUIS_LE_PROFIL_0332` est celle d'entre 0332 et 0441.
"""

from app.utils.delais_rgpd import DELAI_TRAITEMENT_DEMANDE_JOURS

DROITS_DEPUIS_LE_PROFIL_ANCIEN = (
    "Les titulaires d'un compte peuvent aussi passer par la messagerie de "
    "l'application, ou exporter et effacer leurs données depuis leur profil."
)

DROITS_DEPUIS_LE_PROFIL_0332 = (
    "Les titulaires d'un compte peuvent aussi passer par la messagerie de "
    "l'application, exporter et effacer leurs données depuis leur profil, et y "
    "<strong>demander la suppression de leur compte</strong>, que l'administration de "
    f"la résidence traite sous {DELAI_TRAITEMENT_DEMANDE_JOURS}\xa0jours au plus."
)

DROITS_DEPUIS_LE_PROFIL = (
    "Les titulaires d'un compte peuvent aussi passer par la messagerie de "
    "l'application, exporter et effacer leurs données depuis leur profil, et y "
    "<strong>supprimer leur compte</strong> : l'effacement est immédiat. Depuis une version de "
    "l'application mobile qui ne le propose pas encore, la demande est traitée par "
    f"l'administration de la résidence sous {DELAI_TRAITEMENT_DEMANDE_JOURS}\xa0jours au plus."
)
