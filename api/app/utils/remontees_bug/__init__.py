"""La REMONTÉE des bugs vers l'éditeur (spec `specs/architecture/remontee-bugs.md`).

Une affaire de catégorie « Bug » ouvre un ticket dans le dépôt PRIVÉ des signalements,
où une tâche cloud le trie et le corrige. Le dépôt public `coprofirst` ne reçoit jamais
le texte d'un utilisateur.

| Module | La question |
|---|---|
| `contrat` | ce qui part — un schéma FERMÉ : ni nom ni adresse de l'auteur, le texte en bloc |
| `github` | comment cela part — la GitHub App, chez la référence seule |
| `file` | QUAND cela part — la file posée avec l'affaire, envoyée et réessayée par une tâche |

Le service `remontee_bugs` est coupé par défaut (« rien ne sort sans accord ») et ne
part, dans ce lot, que de la RÉFÉRENCE : une réplique passera par le relais de la
plateforme (lot 3), sans jamais détenir la clé de l'App.
"""
