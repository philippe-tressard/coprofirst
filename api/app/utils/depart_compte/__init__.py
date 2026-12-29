"""Fermer le compte d'une personne partie de la copropriété (#4132).

## La règle, telle que la politique de confidentialité l'annonce

Un départ ENREGISTRÉ (fin d'un bail, vente d'un lot) et plus aucun rattachement : la personne est
prévenue, puis son compte est désactivé trente jours après la plus tardive de deux dates, le
départ et ce message. **Pas de message parti, pas de fermeture.** Le jour venu, un courriel lui
confirme la fermeture (#4330). Le conseil peut fermer plus tôt
ou garder ouvert, avec un motif. Un compte sans départ enregistré n'est jamais fermé d'office : il
est montré, un rattachement peut manquer. La déclaration d'un arrivant ne ferme le compte de
personne.

| Module | Ce qu'il porte |
|---|---|
| `regles` | le délai, qui est rattaché, qui est parti et quand |
| `message` | ce que la personne et le conseil reçoivent |
| `fermeture` | la fermeture elle-même, et sa trace |
| `tache` | le passage quotidien : prévenir, fermer |
| `conseil` | la liste, et les deux gestes du conseil |

`regles` n'importe ni courriel ni seed : le gabarit de la politique lit son délai.
"""
