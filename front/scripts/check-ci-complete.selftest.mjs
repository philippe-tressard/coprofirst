/**
 * L'autotest de `lint:ci` (#3448) — les trois mutations du workflow que l'audit du
 * 13/12/2026 a vues passer, les deux règles sur les autotests, et l'accord de sa
 * lecture avec celle du rejeu au poste (`ci_extraire`, `scripts/lib/lib-ci-replay.sh`).
 *
 * Usage : node scripts/check-ci-complete.mjs --selftest
 */
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { autotest } from './lib-autotest.mjs';
import { commandesLancees } from './lib-workflow-ci.mjs';

const RACINE = fileURLToPath(new URL('../../', import.meta.url));

/** Un workflow minimal : un job, deux étapes qui lancent `lint:a` et `lint:b`. */
const SAIN = `name: CI
jobs:
  build:
    runs-on: ubuntu-latest
    if: \${{ !cancelled() }}
    steps:
      - uses: actions/checkout@v4
      - name: Lint A
        run: npm run lint:a
      - name: Lint B et e2e
        run: |
          # lint:c n'est cité qu'en commentaire
          npm run lint:b
          npm run e2e -- --shard=1/2  # la suite de navigateur
      - name: Alerte
        if: failure()
        run: npm run lint:d
`;

const SCRIPTS = {
	'lint:a': 'node scripts/check-a.mjs --selftest && node scripts/check-a.mjs',
	'lint:b': 'node scripts/check-b.mjs',
	'lint:c': 'node scripts/check-c.mjs',
	'lint:d': 'node scripts/check-d.mjs',
	e2e: 'playwright test',
};

const lances = (workflow) => [...verifierDe(workflow).lances].sort();
let verifierDe;

/** Les `npm run <nom>` que le rejeu au poste extrait — `null` si bash est injoignable. */
function lancesParLeRejeu() {
	const r = spawnSync(
		'bash',
		['-c', '. scripts/lib/lib-ci-replay.sh && ci_extraire < .github/workflows/ci.yml'],
		{ cwd: RACINE, encoding: 'utf8' },
	);
	if (r.status !== 0) return null;
	return new Set([...r.stdout.matchAll(/npm run ([\w:.-]+)/g)].map((m) => m[1]));
}

export function autotestCiComplete({ verifier }) {
	verifierDe = (workflow, sources = {}, dispenses = {}) =>
		verifier({ scripts: SCRIPTS, workflow, sources, dispenses });
	const { cas, fin } = autotest('lint:ci', (f) => f());

	cas(
		'le workflow sain lance a, b et e2e — ni le commentaire, ni l’alerte',
		['e2e', 'lint:a', 'lint:b'],
		() => lances(SAIN),
	);
	cas('mutation 1 : l’étape `lint:a` commentée', ['e2e', 'lint:b'], () =>
		lances(SAIN.replace('        run: npm run lint:a', '        # run: npm run lint:a')),
	);
	cas('mutation 2 : la ligne `npm run e2e` retirée', ['lint:a', 'lint:b'], () =>
		lances(SAIN.replace(/^ *npm run e2e.*\n/m, '')),
	);
	cas('mutation 3 : le job en `if: false`', [], () =>
		lances(SAIN.replace('if: ${{ !cancelled() }}', 'if: false')),
	);
	cas('mutation 3 bis : le job en `if: ${{ false }}`', [], () =>
		lances(SAIN.replace('if: ${{ !cancelled() }}', 'if: ${{ false }}')),
	);
	cas(
		'un script lancé par un autre script npm est lancé',
		['e2e', 'lint:a', 'lint:b', 'lint:c'],
		() =>
			[
				...verifier({
					scripts: { ...SCRIPTS, 'lint:b': 'npm run lint:c' },
					workflow: SAIN,
					sources: {},
					dispenses: {},
				}).lances,
			].sort(),
	);
	cas('les manquants nomment c et d', ['lint:c', 'lint:d'], () => verifierDe(SAIN).manquants);
	cas(
		'un fichier qui accepte `--selftest` sans être lancé avec est relevé',
		['check-b.mjs'],
		() =>
			verifierDe(SAIN, {
				'check-a.mjs': "if (process.argv.includes('--selftest')) {}",
				'check-b.mjs': "if (process.argv.includes('--selftest')) {}",
			}).autotestsNonLances,
	);
	cas(
		'un `--selftest` cité en commentaire seulement ne vaut pas autotest',
		['check-c.mjs'],
		() =>
			verifierDe(SAIN, { 'check-c.mjs': '// node scripts/check-c.mjs --selftest\n' }).sansEpreuve,
	);
	cas(
		'la délégation à `lib-source-unique.controler` vaut autotest',
		[],
		() =>
			verifierDe(SAIN, {
				'check-b.mjs': "import { controler } from './lib-source-unique.mjs';\ncontroler({});",
			}).sansEpreuve,
	);
	cas(
		'une dispense qui ne sert plus est relevée',
		['check-a.mjs', 'check-z.mjs'],
		() =>
			verifierDe(
				SAIN,
				{ 'check-a.mjs': "process.argv.includes('--selftest')" },
				{ 'check-a.mjs': 'x', 'check-z.mjs': 'x' },
			).dispensesPerimees,
	);
	cas(
		'une bibliothèque qui lit `--selftest` sans se savoir lancée est relevée',
		['lib-a.mjs'],
		() =>
			verifierDe(SAIN, {
				'lib-a.mjs': "if (process.argv.includes('--selftest')) { selftest(); }",
				'lib-b.mjs':
					"if (lanceDirectement(import.meta.url) && process.argv.includes('--selftest')) {}",
				'lib-c.mjs': '// node scripts/lib-c.mjs --selftest\nexport const x = 1;',
				'check-d.mjs': "if (process.argv.includes('--selftest')) {}",
			}).bibliothequesSansGarde,
	);
	cas(
		'l’annexe `.regles.mjs` n’est pas un contrôle',
		[],
		() => verifierDe(SAIN, { 'check-a.regles.mjs': 'export const X = 1;' }).sansEpreuve,
	);

	//  Les deux lectures du workflow — ce module et le rejeu — voient les mêmes `npm run`.
	cas('lint:ci et le rejeu au poste lisent les mêmes `npm run` dans ci.yml', [], () => {
		const rejeu = lancesParLeRejeu();
		if (rejeu === null) return 'INCONNU : bash ou ci_extraire injoignable';
		const workflow = readFileSync(new URL('.github/workflows/ci.yml', `file://${RACINE}`), 'utf8');
		const ici = new Set(
			commandesLancees(workflow).flatMap((c) =>
				[...c.commande.matchAll(/npm run ([\w:.-]+)/g)].map((m) => m[1]),
			),
		);
		return [
			...[...ici].filter((n) => !rejeu.has(n)).map((n) => `lint:ci seul : ${n}`),
			...[...rejeu].filter((n) => !ici.has(n)).map((n) => `rejeu seul : ${n}`),
		].sort();
	});
	fin();
}
