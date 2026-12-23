"""Gabarit légal : la conservation des sauvegardes (#3802, 21/12/2026).

La politique disait « Sauvegardes : selon la configuration », sans durée, alors que le code
applique trois rotations : la sauvegarde quotidienne de chaque serveur, base et fichiers
déposés (`utils/backup._rotate_backups`, nombre réglé par l'administration,
`models/sauvegarde.ConfigSauvegarde`) ; les exports complets de la copropriété
(`routers/admin/export_copropriete.GARDER`) ; la copie hors site tirée sur le poste du
responsable du site (`scripts/poste/export-hors-site.sh`, `EXPORT_KEEP`). Une donnée
supprimée de l'application vit dans ces copies jusqu'à leur remplacement : la puce le dit.

Les deux nombres qui ne vivent pas dans un module importable sans cycle sont répétés ici,
et `test_politique_traitements_reels` les tient égaux au code. `SAUVEGARDES_ANCIEN` reste
pour la migration qui le remplace dans le texte servi. Les archives des pièces retirées des
dossiers clos (`conservation_copie`) n'ont pas encore de durée sur le poste : #3802.

`SERVEUR_DE_SECOURS` (#3878, 22/12/2026) : le volume des fichiers n'est pas répliqué, et
un fichier effacé sur le serveur qui sert reste sur l'autre jusqu'à ce que celui-ci prenne
le relais et rejoue l'effacement (`utils/effacements`) — armé sur l'accord écrit de
l'administrateur le 22/12/2026 (`REJEU_EFFACEMENTS`). Sa traduction anglaise suit
(`contenus_legaux_en`, jamais servie avant relecture).
"""

from app.models.sauvegarde import ConfigSauvegarde

#: La rédaction d'origine, sans durée.
SAUVEGARDES_ANCIEN = "<li>Sauvegardes\xa0: selon la configuration.</li>"

#: `routers/admin/export_copropriete.GARDER`.
EXPORTS_GARDES = 3
#: Le défaut d'`EXPORT_KEEP`, dans `scripts/poste/export-hors-site.sh`.
COPIES_HORS_SITE_GARDEES = 2

#: Le nombre de sauvegardes gardées par défaut, que l'administration règle.
VERSIONS_SAUVEGARDE = ConfigSauvegarde.model_fields["nb_versions_conservees"].default

SAUVEGARDES = (
    "<li>Sauvegardes\xa0: une copie de la base et des fichiers déposés est faite chaque "
    f"jour, et chaque serveur garde les <strong>{VERSIONS_SAUVEGARDE}\xa0dernières</strong> — un "
    "nombre que l'administration peut régler —, puis les remplace. Les exports complets "
    "de la copropriété, faits à la demande de l'administration, ne gardent que les "
    f"<strong>{EXPORTS_GARDES}\xa0derniers</strong>, et la copie hors site que le "
    "responsable du site tire des sauvegardes, les "
    f"<strong>{COPIES_HORS_SITE_GARDEES}\xa0dernières</strong> par défaut. Une donnée "
    "supprimée de l'application reste dans ces copies jusqu'à ce qu'elles soient "
    "remplacées.</li>"
)

#: Le fichier effacé qui attend, sur le serveur de secours, de prendre le relais.
SERVEUR_DE_SECOURS = (
    "<li>Serveur de secours\xa0: là où le site est servi par deux serveurs qui se relaient "
    "chaque nuit, un fichier supprimé de l'application reste sur le serveur de secours "
    "jusqu'à ce qu'il prenne le relais, au plus tard la nuit suivante, et il y est alors "
    "effacé à son tour.</li>"
)
SERVEUR_DE_SECOURS_EN = (
    "<li>Standby server: where the site is served by two servers that take turns every "
    "night, a file deleted from the application stays on the standby server until it takes "
    "over, at the latest the following night, and is then deleted there too.</li>"
)

__all__ = [
    "COPIES_HORS_SITE_GARDEES",
    "EXPORTS_GARDES",
    "SAUVEGARDES",
    "SAUVEGARDES_ANCIEN",
    "SERVEUR_DE_SECOURS",
    "SERVEUR_DE_SECOURS_EN",
    "VERSIONS_SAUVEGARDE",
]
