"""La REMONTÉE des bugs vers l'éditeur (spec `specs/architecture/remontee-bugs.md`).

Une affaire de catégorie « Bug » ouvre un ticket dans le dépôt PRIVÉ des signalements,
où un robot le trie et le corrige. Le dépôt public `coprofirst` ne reçoit jamais
le texte d'un utilisateur.

| Module | La question |
|---|---|
| `contrat` | ce qui part — un schéma FERMÉ : ni nom ni adresse de l'auteur, le texte en bloc |
| `github` | comment cela part — la GitHub App, chez la référence seule |
| `file` | QUAND cela part — la file posée avec l'affaire, envoyée et réessayée par une tâche |
| `dialogue` | ce que l'éditeur dit à l'auteur dans son dossier, et ce qui lui revient (#3732) |
| `reclassement` | un faux bug proposé dans une catégorie de la copropriété, que l'auteur accepte ou non (#3733) |
| `tri` | ce que le robot du dépôt privé décide d'un signalement — verdict fermé, gestes permis (#3735) |

Le service `remontee_bugs` est coupé par défaut (« rien ne sort sans accord »). La
RÉFÉRENCE appelle GitHub elle-même ; une réplique, dont le bail accorde le service, passe
par le relais de la plateforme (`transport`, `sortants`, #3734), sans jamais détenir la
clé de l'App.
"""
