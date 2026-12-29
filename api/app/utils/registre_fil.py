"""Le REGISTRE d'un élément du Fil — urgent, épinglé ou fil. Une règle, écrite ici (#3169).

## Les trois registres du fil

Chaque élément appartient à UN registre :

1. 🔴 `urgent` — « qu'est-ce qui brûle ? » ;
2. 📌 `epingle` — « qu'est-ce qu'il ne faut pas perdre de vue ? » ;
3. `fil` — « quoi de neuf ? ».

Le plus grave l'emporte : un élément urgent ET épinglé n'est qu'urgent. L'épinglé n'est
pas fondu dans les urgences : l'urgence s'auto-périme, l'épinglage non.

## La règle

Elle était écrite QUATRE fois : le site (`estUrgent`, `estEpingle` de `#lib/flux.ts`),
l'app iOS (`ElementDuFil.urgent`), l'app Android (`ElementDuFil.kt`), et l'écran de hall
(v3.129.0, coupé depuis #3183), qui divergeait sur deux points. La plus déployée
prévaut (`standards/02` §4 bis), enrichie d'un cas :

- **urgent** : priorité haute et NON CLOSE, actualité ou affaire, suites comprises. Seuls
  la clôture et le retrait de « Urgent » l'en font sortir (arbitrage n° 130, #4339). Jusqu'au
  29/12/2026 une affaire en sortait à sa première suite : un accusé de réception du syndic
  y suffisait, le problème entier.
  Une affaire CLOSE n'est jamais urgente. Le site voulait l'écrire pour une
  actualité (`statut !== 'resolu'`) mais comparait un mot sans accent qu'aucun statut ne
  porte (`résolu`) : la condition ne servait jamais.
- **épinglé** : une actualité épinglée, ou une affaire épinglée NON CLOSE (#3653). La règle
  de #3169 laissait l'affaire épinglée au fil — seule l'actualité portait l'épingle au Fil du
  site. Signalé à l'écran le 16/12/2026 : une affaire épinglée et urgente, déjà suivie, ne
  paraissait nulle part en haut de l'accueil, alors que le manuel y promet « ce que le
  conseil syndical a épinglé ». Une affaire close n'y est plus : elle n'est plus à garder en vue (`utils/desepinglage` la dépingle ensuite).

`registre_de` est PURE ; `routers/flux.get_flux` lui fournit ce que dit la carte
(`registre_de_la_carte`). Le plafond (3 urgences) n'est PAS la règle : c'est la taille d'un
bandeau, propre à chaque écran (l'accueil du site, la TV).

🔒 `test_registre_fil.py` : la table de vérité ; `test_registre_fil_http.py` : ce que sert `/flux`.
"""

from __future__ import annotations

from typing import Literal


Registre = Literal["urgent", "epingle", "fil"]


def registre_de(*, actualite: bool, priorite_haute: bool, close: bool, epingle: bool) -> Registre:
    """Le registre d'un élément du Fil. PURE."""
    if priorite_haute and not close:
        return "urgent"
    return "epingle" if epingle and (actualite or not close) else "fil"
