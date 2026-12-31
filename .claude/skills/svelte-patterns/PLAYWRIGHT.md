# svelte-patterns — Tests de navigateur (Playwright)

Annexe de `SKILL.md`, chargée à la demande (#2910) : avant d'écrire ou de corriger un
test sous `front/e2e/`.

### Tests de navigateur (Playwright) — `front/e2e/`, job `e2e-frontend`

Venu de `CLAUDE.md` (#2709). Lancer : `cd front && npm run e2e`.

- Profils **bureau ET mobile**. En CI, quatre tranches Chromium (`--shard`) et une WebKit ;
  le check requis « Tests de navigateur (Playwright) » est l'agrégat `e2e-verdict` (#2632).
  Un `test.only` y est refusé (`forbidOnly`, `playwright.config.ts`).
- **Un test qui mesure la mise en page se joue aussi sous WebKit** (#2640) : son titre finit
  par `@mise-en-page` (`e2e/mise-en-page.ts`) ; une mesure du défilement sans elle est
  refusée (`npm run lint:e2e-mise-en-page`). Le profil se lit par
  `info.project.use.isMobile` (mise en page du téléphone) ou `hasTouch` (pointeur grossier),
  jamais par son nom : sous `webkit-bureau`, `name !== 'bureau'` sautait un test étiqueté
  (#3447). Le nom ne sert qu'à nommer une capture ; le même lint refuse tout autre usage.
- **Un `import()` a toujours un destinataire** (#2683) : rattrapé (`.catch`, `try`) ou rendu à
  qui y répond (`charger={() => import(…)}` de `ChargementDiffere`) — sous WebKit, un rejet
  sans destinataire devient une exception de la page. `npm run lint:imports-rattrapes` ;
  `e2e/import-interrompu.spec.ts` (`@moteur`). Les `ECONNREFUSED` du journal viennent du proxy
  de `/telemetry/collect`, sans API derrière.
- **Un test ne quitte un écran qu'à son état final** (#2807) : une lecture lancée pendant un
  `page.goto` fait écrire à WebKit `Fetch API cannot load … due to access control checks.`,
  que Playwright compte comme exception de la page — même rejet rattrapé. Attendre ce que
  l'écran affiche une fois chargé, jamais filtrer le message ni rattraper dans le client
  (`e2e/admin-a-traiter.spec.ts`, `LECTURES_TARDIVES`).
- **Un spec qui date ses données fixe l'horloge du navigateur** (#3306) :
  `page.clock.setFixedTime(<le jour de ses données>)` dans un `test.beforeEach`
  (`echeance-gouttiere-fil.spec.ts`). Sinon il vieillit avec le calendrier et casse le jour
  où ses données franchissent un seuil d'âge de l'écran (30 jours avant les Archives,
  plafond de 377 jours du tableau de bord) : le 09/12/2026, toutes les PR étaient bloquées.
  Un « maintenant » lu côté Node passe par `maintenant()` (`e2e/horloge.ts`), jamais
  `Date.now()` ni `new Date()` (`lint:e2e-mise-en-page`, hors code joué dans la page). Une
  heure que le navigateur tient à son horloge réelle — l'échéance d'un cookie à `Max-Age`,
  que `page.clock` n'avance pas — se compare à `Date.now()`, déclarée dans `HEURE_REELLE`.
  🔒 Quatre tranches de la CI rejouent la suite deux ans plus tard (`E2E_AVANCE_JOURS=730`,
  bureau seul) — sur la PR `dev → main`, chaque nuit sur `main` et à la demande, plus sur une
  PR de lot (#3454, `scripts/ci/tranche-e2e.sh`). Un rouge y bloque donc le TRAIN : un lot qui
  écrit ou change un spec daté la joue avant sa PR —
  `cd front && E2E_AVANCE_JOURS=730 npx playwright test --project=bureau <spec>`, ou
  `gh workflow run ci.yml --ref <branche>`.
- **Une réponse simulée prend le type du client** (#3446) : `const LOT: MonLot = {…}`, le type
  importé de `src/lib/api` (import de type seul, effacé à la collecte). Un champ que l'API
  ajoute s'ajoute alors au témoin, sinon le test éprouve un écran qui n'existe pas (une
  cellule vide passait pour un rendu). 🔒 `npm run check:e2e` (`e2e/tsconfig.json`, strict,
  `/src/*` résolu pour les `import('/src/lib/…')` joués dans le navigateur).
- Un écran authentifié se rend avec l'**API simulée** (`e2e/depot-fichier.spec.ts`,
  `e2e/ligne-pastilles.spec.ts`) ; le motif d'interception vise le chemin `/api/` du serveur
  seulement, sinon il attrape `/src/lib/api/…` (`standards/05` §13).
- Position ou taille lue juste après l'ouverture d'une boîte : `boiteStable` (`e2e/aides.ts`),
  jamais `boundingBox()` seul (#1625).
- Une cible tactile (44 px) : `attendreCibleTactile` au doigt, `attendreSousLaCibleTactile` à la
  souris (`e2e/cible-tactile.ts`), jamais une comparaison à 44 : `boundingBox()` rend 43,99997
  pour 44 (#4451, `npm run lint:cible-tactile`).
- « La page ne défile pas en largeur » : `attendreSansDefilementHorizontal`
  (`e2e/defilement.ts`), précédée d'`elargirLeTexte` pour un tableau ou une longue rangée
  (#2437, `npm run lint:defilement`).
- Un spec prend `test` et `expect` dans `./aides`, jamais dans `@playwright/test` (`npm run
  lint:e2e-test`) : ce `test`-là fait échouer toute exception de la page (#1475),
  et tout écran tombé sur la page d'erreur, que `pageerror` ne voit pas (`page-tombee.ts`, #4043). Une réponse
  simulée qui ne se devine pas au chemin se déclare dans `REPONSES_PAR_DEFAUT` (`e2e/reponses-par-defaut.ts`).
- Une lecture qui ne réessaie pas (`count()`, `allTextContents`, `textContent()`,
  `innerText()`, `isVisible()`) suivie d'un `expect` vit dans un `expect.poll`, ou se déclare
  dans `DECLAREES` (`npm run lint:e2e-lectures`, #1830).
- Le serveur des tests écoute sur `127.0.0.1`, et les tests le visent là, jamais `localhost`
  (#1732, `npm run lint:e2e-serveur`).
- Aucun rechargement de Vite pendant les tests (#1421) : une dépendance chargée par un
  `import()` dynamique se déclare dans `optimizeDeps.include` (`vite.config.ts`) — `npm run
  lint:optimize-deps`.
- Un délai d'hydratation dépassé se lit au bilan **⏱ hydratation** en fin de sortie
  (`test-results/hydratation.json`).
