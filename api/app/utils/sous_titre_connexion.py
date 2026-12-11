"""Le SOUS-TITRE de la connexion et de la couverture du manuel imprimé — une règle (#3354).

## Le défaut se traduit, ce qu'une copropriété a réécrit reste dans sa langue

Le réglage `login_sous_titre` (Admin › Présentation › Connexion et pied de page) se lit
sur deux rendus : l'écran de connexion et la page de garde du manuel PDF. Le seed le pose
au texte du PRODUIT, `DEFAUT` : jusqu'au 11/12/2026, les deux rendus le montraient tel
quel, donc en français à l'interface anglaise — personne ne l'avait pourtant réécrit.

La règle (`ux-patterns`, zone traduite) : un texte du produit se dit dans la langue du
lecteur ; ce qu'une copropriété a écrit reste dans la sienne, et le dit (`lang="fr"`).
Elle se calcule ICI, une fois, pour les deux rendus :

- le manuel PDF appelle `affiche` (texte et langue du texte) ;
- l'écran de connexion lit `CLE_PUBLIQUE` (« réécrit ? »), publiée par `GET /config`, et
  traduit le défaut par son catalogue. Le fait se publie, pas le texte traduit : `GET
  /config` est public, donc sans compte, et ne connaît pas la langue choisie au Profil.

Un réglage absent vaut le défaut ; vidé, il n'affiche rien (choix de la copropriété).
🔒 `tests/test_sous_titre_connexion.py`.
"""

from __future__ import annotations

from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import texte

#: La clé du réglage (`ConfigSite`).
CLE = "login_sous_titre"

#: Le texte du produit, que le seed pose — sa traduction est au catalogue (`textes`).
DEFAUT = "Votre espace numérique de résidence"

#: La clé calculée de `GET /config` : `"1"` quand la copropriété a réécrit le sous-titre.
CLE_PUBLIQUE = "login_sous_titre_reecrit"


def reglage(valeur: str | None) -> str:
    """Le réglage tel qu'il s'applique : absent, le défaut ; présent, sans ses blancs."""
    return DEFAUT if valeur is None else valeur.strip()


def reecrit(valeur: str | None) -> bool:
    """La copropriété a-t-elle écrit autre chose que le texte du produit ?"""
    return reglage(valeur) != DEFAUT


def affiche(valeur: str | None, langue: str) -> tuple[str, str]:
    """Le sous-titre à afficher dans `langue`, et la langue dans laquelle il est écrit."""
    if reecrit(valeur):
        return reglage(valeur), LANGUE_PAR_DEFAUT
    return texte(DEFAUT, langue), langue
