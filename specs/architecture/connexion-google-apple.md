# Connexion par Google et Apple (#3775, lot 2)

> 🧭 **Codée** (25/12/2026), désactivée sans identifiants. **Où la vérité se lit** : les
> règles, en tête des modules nommés ici ; ce document garde les décisions et leurs raisons.

## 1. Le besoin

Une personne qui s'inscrit ne veut pas d'un mot de passe de plus. Une personne déjà inscrite
peut vouloir quitter le sien, à sa demande, depuis son profil. Rien n'est obligatoire : le mot
de passe et la passkey restent.

## 2. Les décisions

| Décision | Pourquoi |
|---|---|
| **Google et Apple seulement** ; ni Microsoft, ni code par courriel | ce que presque tout le monde a déjà ; l'App Store demande une offre comme celle d'Apple à côté de Google |
| **Jamais de lien sur la seule adresse de courriel** | qui obtient l'adresse prendrait le compte : le lien se pose d'une session ouverte, mot de passe redemandé |
| **Une identité inconnue passe par l'inscription**, validée par le conseil | Google prouve une adresse, pas l'appartenance à la copropriété |
| **Une adresse de retour par installation**, sur son `ORIGIN` | les fournisseurs en plafonnent le nombre ; elle compte des sites, jamais des personnes |
| **Les identifiants sont ceux de l'éditeur**, dans le `.env` de l'installation | un opérateur n'a pas à ouvrir un compte de développeur |
| **Deux copropriétés, deux comptes** | chacune est étanche (`multi-coproprietes.md`, D8) |
| **Aucun fournisseur d'identité tiers** (Keycloak), mais des liens `(fournisseur, sujet, compte)` standard | une migration reste possible |
| **La passkey d'un administrateur reste exigée** | Google ne doit pas la contourner |

## 3. Le parcours

```
 Navigateur                       Installation                       Google / Apple
  │── POST …/connexion/depart ───▶│ tire state, nonce, secret d'onglet
  │◀── adresse, navigateur ───────│
  │ garde « navigateur » (sessionStorage)
  │───────────────────────────────────────────────────────────────────▶│ confirme
  │                               │◀── /api/plateforme/identites/retour ─│ code, state
  │◀── 303 /auth/retour-identite#etat=…&code=… (adresse de la copropriété)
  │── POST …/connexion {etat, code, navigateur} ─▶│ échange le code, vérifie le jeton
  │◀── session ouverte, ou jeton d'inscription ───│
```

- **Le secret de l'onglet** lie le retour au navigateur parti : un lien de retour fabriqué
  par un autre n'ouvre rien.
- **Le relais ne juge rien** : il lit la copropriété dans `state` et y renvoie. Le code voyage
  dans le fragment, que ni les journaux ni l'en-tête `Referer` ne portent.
- **Un compte sans mot de passe** (`UserRead.sans_mot_de_passe`) en choisit un par un lien, demandé
  au Profil ou par « Mot de passe oublié ». Il lui en faut un pour les gestes qui le redemandent. Le dernier moyen
  d'entrer ne se retire pas.

## 4. Où vivent les règles

- `api/app/auth/oidc.py` — le protocole, sans compte ni session ;
- `api/app/auth/identites_externes.py` — connexion, inscription, lien, retrait ;
- `api/app/routers/auth_identites.py`, `identites_retour.py` — les routes ;
- `front/src/lib/identites.ts`, `front/src/routes/auth/retour-identite/` — l'aller-retour.

🔒 `api/tests/test_oidc.py`, `test_identites_externes.py`, `front/e2e/identites-externes.spec.ts`.

## 5. Ce qui reste

- **La mise en service** : les identifiants chez Google et chez Apple, posés par l'éditeur.
  Tant qu'ils manquent, le parcours n'est éprouvé que contre un fournisseur simulé. Sur la
  référence, `scripts/exploitation/poser-secret-push.sh` les pose dans les deux `.env` : le
  client de Google s'il déclare l'adresse de retour, la clé d'Apple avec
  `--connexion <Services ID>` — sans quoi elle remplacerait celle des notifications iPhone.
- **L'adresse masquée d'Apple** (« Masquer mon adresse ») : Apple ne relaie que les
  expéditeurs déclarés chez lui (*Sign in with Apple for Email Communication*).
- **Le site installé sur l'écran d'accueil d'un iPhone** : à essayer sur un appareil, le
  secret de l'onglet devant survivre à l'aller-retour.
- **Les apps iOS et Android**, par leurs propres tickets.
