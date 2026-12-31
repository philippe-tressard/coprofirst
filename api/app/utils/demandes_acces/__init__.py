"""Traiter une demande de badge ou de télécommande, du stock à la facturation (#4370).

| Module | Ce qu'il porte |
|---|---|
| `etapes` | les étapes d'une demande, leur ordre, laquelle est faite |
| `reglages` | prix, site de gestion, stock par bâtiment ou commun, seuil |
| `stock` | ce qui reste, l'entrée en stock, l'alerte |
| `creation` | la demande d'un résident, ou celle que le conseil saisit en son nom |
| `gestes` | ce que fait chaque étape |
| `facturation` | qui paie, à qui part le courriel |
| `badges` | ce que le demandeur a déjà, et la liste qu'on peut lui envoyer |
| `lecture` | ce que l'écran du conseil lit |
| `conservation` | ce qui s'efface après la clôture |

Un seul registre : un badge en stock est un badge du parc sans lot, ni porteur, ni prestataire.
Le parcours change ces lignes ; il n'en tient pas une seconde liste.
"""
