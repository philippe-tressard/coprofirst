"""Un second locataire chez le même bailleur : du même foyer, ou à la place du premier (#4323).

## La demande (28/12/2026)

Deux locataires se déclarent sur le même logement. Deux explications :

- **le même foyer** — confirmé si le nom de famille est le même ;
- **un remplacement** — confirmé si le second est un nouvel arrivant.

Rien ne le disait à personne : le second restait sans lot (`rattachement_locataire._deja_loue` se
tait), ou partageait le lot et ses badges avec un locataire parti depuis longtemps.

## Ce que fait ce paquet

- `personnes` : qui loue quoi aujourd'hui, une personne par compte ou par nom saisi ;
- `detection` : les cas, calculés à CHAQUE lecture. Rien n'est enregistré, donc les situations
  anciennes sortent d'elles-mêmes, et un cas réglé ailleurs disparaît seul ;
- `accord` : qui fait attendre un nouveau locataire, que le conseil confirme d'abord (#4456) ;
- `gestes` : ce que le conseil décide — même foyer, ou départ de l'un des deux ;
- `conseil` : ce que l'écran « Comptes & accès » en lit.

Une hypothèse n'est jamais un geste : seul le conseil enregistre un départ, qui retire un lot et
des badges.
"""
