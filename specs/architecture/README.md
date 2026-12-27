# Architecture technique

> ⚠️ **Spécification d'origine** — le site a évolué depuis, le [manuel utilisateur](../../docs/manuel-utilisateur.html) fait foi (voir [`specs/README.md`](../README.md)).

## Sommaire

- [Vue d'ensemble](vue-ensemble.md)
- [Stack technique](stack.md)
- [Modèle de données](modele-donnees.md)
- [Lots, circulations et périmètres](lots-et-perimetres.md) — la règle générale d'un règlement de copropriété : un lot est situé dans un bâtiment, desservi par une circulation, et contribue à des clés de charges ; l'impact sur la visibilité et les badges
- [API](api.md)

## Cible

- [Conservation des affaires](conservation-affaires.md) — **en conception** (16/10/2026, #2014) : à l'échéance (10, 5 ou 2 exercices selon la catégorie), une affaire perd ses pièces jointes, archivées sur le PC, et ses auteurs, et garde son texte.
- [Notifications push](notifications-push.md) — **en conception** (02/11/2026, #2458) : le relais APNs de la plateforme, seul détenteur de la clé d'Apple ; une installation l'appelle par une requête signée et son bail, la charge ne porte aucune donnée personnelle. Pour l'application iOS native, qui s'ajoute à la PWA ([stack.md § Application mobile](stack.md#application-mobile), #2460).
- [Connexion à l'app par le navigateur](connexion-app-par-navigateur.md) — **serveur et page codés, apps à venir** (25/12/2026, #3905) : la passkey d'un administrateur dans les apps, là où l'appareil ne la présente pas lui-même (iOS hors des domaines inscrits, Android avant 14). La page du site la vérifie et remet à l'app un code à usage unique, par un lien que le système ne livre qu'à elle.
- [Connexion par Google et Apple](connexion-google-apple.md) — **codée** (25/12/2026, #3775) : s'inscrire sans mot de passe ou lier son compte, une adresse de retour par installation, désactivée tant que l'installation n'a pas ses identifiants.
- [Remontée des bugs](remontee-bugs.md) — **en cours** (19/12/2026) : un dossier « Bug » ouvre un ticket dans le dépôt privé des signalements, trié et corrigé par une tâche cloud ; l'utilisateur est informé dans son dossier, rien de personnel ne part.
- [Plan des lots](plan-des-lots.md) — **en conception** (23/12/2026, D29) : le plan à l'échelle de chaque niveau, dans toute copropriété. Les contours viennent du cadastre et de l'IGN, la disposition intérieure se saisit dans un éditeur avec une aide (découpage par les tantièmes). Il montre une situation, jamais une personne.
- [Multi-copropriétés](multi-coproprietes.md) — **architecture cible, en conception** (07/10/2026) : une application, une base PostgreSQL par copropriété, chaque copropriété un caisson étanche. Ce fichier, lui, n'est pas historique : il se tient à jour à chaque arbitrage.
