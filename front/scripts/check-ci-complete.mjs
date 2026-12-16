/**
 * Garde-fou : un contrôle déclaré dans `package.json` doit être LANCÉ par la CI.
 *
 * ## Pourquoi il existe (#561, 28/08/2026 — et c'est arrivé le soir même)
 *
 * `lint:a11y` a été écrit, éprouvé en le déclenchant, déclaré dans
 * `package.json`… et son étape de CI **n'est pas partie dans le commit** : un
 * `git add -A front` ne prend pas `.github/`. Le contrôle existait, il était
 * juste, et **rien ne l'exécutait**.
 *
 * ⚠️ **SA PORTÉE ÉTAIT PLUS ÉTROITE QUE SA PROMESSE** (08/09/2026). Il ne
 * regardait que les scripts `lint:*`, quand la phrase ci-dessus dit « un contrôle
 * déclaré dans `package.json` ». `e2e` lui a donc échappé : seize tests de
 * navigateur écrits le 06/09, dans le dépôt, exécutés par personne pendant deux
 * jours. **Le garde-fou contre ce défaut avait exactement ce défaut** — et son
 * message de succès, « tous lancés par la CI », était faux sans mentir.
 *
 * La lecture est désormais une liste NOIRE : tout script compte, sauf ceux qu'on
 * écarte nommément. Un script ajouté demain est exigé par défaut.
 *
 * 🔴 C'est le pire des faux verts, parce qu'il ne ressemble pas à une panne :
 * `npm run lint:a11y` marche quand on le tape, la CI est verte, et le dépôt
 * n'est plus protégé. Le même défaut a déjà frappé ici deux fois — `--selftest`
 * exposé mais jamais lancé (`lib-analyse-styles`, #562), et `check-stack.sh`
 * retiré du cron d'un nœud (#301).
 *
 * ⚠️ Ce contrôle ne dit pas qu'un contrôle est BON. Il dit qu'il TOURNE. C'est
 * une question plus étroite, et c'est justement celle que personne ne posait.
 *
 * ## Il juge ce qui PART, et les autotests (#3448, #3452 — 13/12/2026)
 *
 * Il cherchait le nom d'un script dans tout le texte du workflow, commentaires
 * compris : une étape commentée, une ligne retirée, un job en `if: false` le
 * laissaient vert. Il ne lit plus que les commandes vivantes
 * (`lib-workflow-ci.commandesLancees`), et exige `npm run <nom>`.
 *
 * Deux règles s'y ajoutent, sur les fichiers de `scripts/` :
 * - un fichier qui accepte `--selftest` est LANCÉ avec, par une commande vivante
 *   ou par un script npm qu'elle lance — quatre ne l'étaient pas ;
 * - un `check-*.mjs` a son `--selftest`, ou il est déclaré dans
 *   `check-ci-complete.regles.mjs` avec sa raison : une liste qui ne fait que baisser ;
 * - une `lib-*.mjs` qui lit `--selftest` le garde par `lanceDirectement(import.meta.url)`
 *   (`lib-autotest`) : importée, elle détournait l'autotest de son importateur (15/12/2026).
 *
 * Usage : npm run lint:ci   (`--selftest` : les trois mutations, et les deux règles)
 */
import { readFileSync } from 'node:fs';
import { basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { EPREUVE_A_CHAQUE_PASSE, SANS_EPREUVE } from './check-ci-complete.regles.mjs';
import { neutraliserCodeur } from './lib-commentaires.mjs';
import { fichiersSources } from './lib-source-unique.mjs';
import { commandesLancees } from './lib-workflow-ci.mjs';
import { echapperMotif } from './lib-balises.mjs';

const PACKAGE = new URL('../package.json', import.meta.url);
const WORKFLOW = new URL('../../.github/workflows/ci.yml', import.meta.url);

/**
 * Les contrôles déclarés que la CI ne lance PAS, chacun avec sa raison.
 *
 * ⚠️ Une entrée qui ne sert plus fait échouer : sinon la liste couvrirait un
 * contrôle redevenu câblé, et masquerait le prochain qui ne l'est pas.
 */
const EXCEPTIONS = {
	//  Vide depuis le 02/10/2026 (#1573). `lint:format` y a figuré sur une raison
	//  périmée (« #419, 51 fichiers à reformater ») alors que le job lançait déjà
	//  `npx prettier --check .` : la même commande, mais sous un nom que ce contrôle
	//  ne reconnaît pas. L'étape appelle désormais `npm run lint:format`.
};

function abandonner(message) {
	//  Un contrôle qui ne peut pas s'exécuter renvoie INCONNU, jamais OK.
	console.error(`\n✗ lint:ci — INCONNU : ${message}\n`);
	process.exit(1);
}

/*  Les scripts qui ne VÉRIFIENT rien : ils construisent, servent, ou ouvrent une
    fenêtre. Les exiger en CI n'aurait aucun sens.

    🔴 Liste NOIRE et non liste blanche, et c'est tout le correctif du 08/09/2026.
    Ce contrôle ne regardait que les scripts `lint:*` — alors que son en-tête
    promet « un contrôle déclaré dans `package.json` doit être LANCÉ par la CI ».
    `e2e` lui a donc échappé : seize tests de navigateur écrits le 06/09, dans le
    dépôt, exécutés par personne pendant deux jours. Le garde-fou CONTRE ce
    défaut avait exactement ce défaut.

    Une liste blanche laisse passer tout ce qu'on n'a pas prévu ; une liste noire
    oblige à écarter chaque nouveau script explicitement — et le contrôle échoue
    si l'une de ses entrées disparaît. Le sens de l'oubli change : il va vers
    l'exigence, pas vers le silence. */
const _INUTILES = ['dev', 'build', 'preview'];

/*  ⚠️ `e2e:ui` ouvre le mode interactif de Playwright : il ATTEND un humain, et
    le lancer en CI bloquerait le job jusqu'au délai d'attente. `e2e`, lui, est
    exigé — c'est la correction du 08/09.

    ⚠️ `lint` et `check` sont des AGRÉGATS : leurs contenus (`prettier --check`,
    `eslint`, `svelte-check`) sont déjà des étapes nommées de la CI. Les exiger par
    leur nom d'agrégat ferait tourner les mêmes contrôles deux fois. */
const _AGREGATS = ['lint', 'check', 'e2e:ui'];

/**
 * Le fichier accepte-t-il `--selftest` ? Lu hors commentaires de code : un en-tête
 * qui le cite ne compte pas. `lib-source-unique.controler` le lit pour le contrôle qui
 * l'appelle, et rejoue alors ses `cas` : ce contrôle-là l'accepte aussi.
 */
export function accepteAutotest(source) {
	const code = neutraliserCodeur(source);
	return (
		/['"`]--selftest['"`]/.test(code) ||
		(/from '\.\/lib-source-unique\.mjs'/.test(code) && /\bcontroler\(/.test(code))
	);
}

/** Les `check-*.mjs` dispensés d'autotest, et pourquoi (`check-ci-complete.regles.mjs`). */
const DISPENSES = {
	...EPREUVE_A_CHAQUE_PASSE,
	...Object.fromEntries(SANS_EPREUVE.map((f) => [f, 'sans épreuve (#3452)'])),
};

/**
 * Le relevé, sans entrée ni sortie. PURE.
 *
 * @param {object} p
 * @param {Record<string, string>} p.scripts   les scripts de `package.json`
 * @param {string} p.workflow                   le texte de `ci.yml`
 * @param {Record<string, string>} p.sources    nom de fichier de `scripts/` → texte
 * @param {Record<string, string>} [p.exceptions]  scripts npm que la CI ne lance pas, et pourquoi
 * @param {Record<string, string>} [p.dispenses]   `check-*.mjs` sans autotest, et pourquoi
 */
export function verifier({
	scripts,
	workflow,
	sources,
	exceptions = EXCEPTIONS,
	dispenses = DISPENSES,
}) {
	const commandes = commandesLancees(workflow).map((c) => c.commande);
	const lances = new Set();
	//  Un script npm lancé lance aussi ceux qu'il appelle (`npm run a && npm run b`).
	const aLire = [...commandes];
	while (aLire.length) {
		for (const [, nom] of aLire.shift().matchAll(/npm run ([\w:.-]+)/g)) {
			if (!lances.has(nom)) {
				lances.add(nom);
				if (scripts[nom]) aLire.push(scripts[nom]);
			}
		}
	}
	const declares = Object.keys(scripts).filter(
		(n) => !_INUTILES.includes(n) && !_AGREGATS.includes(n),
	);
	const manquants = declares.filter((n) => !lances.has(n) && !(n in exceptions));
	const perimees = Object.keys(exceptions).filter((n) => !declares.includes(n) || lances.has(n));

	//  Ce qui s'exécute : les commandes vivantes, et le corps des scripts npm lancés.
	const execute = [...commandes, ...[...lances].map((n) => scripts[n] ?? '')].join('\n');
	const lanceAvecAutotest = (fichier) =>
		new RegExp(`(^|[\\s/])${echapperMotif(fichier)}\\s+--selftest\\b`, 'm').test(execute);
	const annexe = (f) => /\.(regles|selftest)\.mjs$/.test(f);
	const accepte = (f) => accepteAutotest(sources[f]);

	const autotestsNonLances = Object.keys(sources).filter(
		(f) => !annexe(f) && accepte(f) && !lanceAvecAutotest(f),
	);
	const sansEpreuve = Object.keys(sources).filter(
		(f) => /^check-.*\.mjs$/.test(f) && !annexe(f) && !accepte(f) && !(f in dispenses),
	);
	const dispensesPerimees = Object.keys(dispenses).filter((f) => !(f in sources) || accepte(f));
	//  Une bibliothèque qui lit `--selftest` sans se savoir lancée joue son autotest à la
	//  place de celui du contrôle qui l'importe, puis sort en 0 (#3452).
	const bibliothequesSansGarde = Object.keys(sources).filter((f) => {
		if (!/^lib-.*\.mjs$/.test(f) || annexe(f)) return false;
		const code = neutraliserCodeur(sources[f]);
		return (
			/['"`]--selftest['"`]/.test(code) && !/lanceDirectement\(\s*import\.meta\.url\s*\)/.test(code)
		);
	});
	return {
		commandes,
		lances,
		declares,
		manquants,
		perimees,
		autotestsNonLances,
		sansEpreuve,
		dispensesPerimees,
		bibliothequesSansGarde,
	};
}

if (process.argv.includes('--selftest')) {
	const { autotestCiComplete } = await import('./check-ci-complete.selftest.mjs');
	autotestCiComplete({ verifier });
} else {
	controler();
}

function controler() {
	let scripts;
	try {
		scripts = JSON.parse(readFileSync(PACKAGE, 'utf8')).scripts ?? {};
	} catch (e) {
		abandonner(`\`package.json\` illisible : ${e.message}`);
	}
	let workflow;
	try {
		workflow = readFileSync(WORKFLOW, 'utf8');
	} catch (e) {
		abandonner(
			`\`.github/workflows/ci.yml\` illisible (${e.message}). Sans lui, ce contrôle ne\n` +
				'  peut rien vérifier — et se taire vaudrait un vert.',
		);
	}
	const dossier = fileURLToPath(new URL('.', import.meta.url));
	const sources = Object.fromEntries(
		fichiersSources(dossier, ['.mjs'])
			.filter((p) => !p.slice(dossier.length).includes('/'))
			.map((p) => [basename(p), readFileSync(p, 'utf8')]),
	);
	const r = verifier({ scripts, workflow, sources });

	//  Cas zéro : rien lu ne veut pas dire « tout va bien », mais « la lecture est cassée ».
	if (r.declares.length < 20) {
		abandonner(`${r.declares.length} script(s) de vérification lu(s), au moins 20 attendus.`);
	}
	//  Le plancher porte sur les commandes, pas sur les `npm run` : un job entier en
	//  `if: false` doit se dire par ses contrôles manquants, pas par une forme illisible.
	if (r.commandes.length < 100) {
		abandonner(
			`${r.commandes.length} commande(s) vivante(s) lue(s) dans le workflow (au moins 100\n` +
				'  attendues) : sa forme ne correspond plus à `lib-workflow-ci`.',
		);
	}
	if (Object.keys(sources).length < 100) {
		abandonner(
			`${Object.keys(sources).length} fichier(s) lu(s) dans \`scripts/\`, au moins 100 attendus.`,
		);
	}
	//  Une entrée d'écartement qui ne correspond plus à aucun script masquerait un homonyme.
	const ecartees = [..._INUTILES, ..._AGREGATS].filter((n) => !(n in scripts));
	if (ecartees.length) {
		abandonner(`ces scripts écartés n'existent plus : ${ecartees.join(', ')}.`);
	}

	const fautes = [];
	if (r.perimees.length) {
		fautes.push(
			'ces exceptions ne servent plus (le contrôle est câblé, ou il a disparu) :\n' +
				r.perimees.map((n) => `  ${n}\n      « ${EXCEPTIONS[n]} »`).join('\n'),
		);
	}
	if (r.manquants.length) {
		fautes.push(
			`${r.manquants.length} contrôle(s) déclaré(s) que la CI ne lance PAS — aucune commande\n` +
				'  vivante `npm run <nom>` (une étape commentée, ou dans un job en `if: false`, ne compte pas) :\n' +
				r.manquants.map((n) => `  npm run ${n}`).join('\n'),
		);
	}
	if (r.autotestsNonLances.length) {
		fautes.push(
			'ces fichiers acceptent `--selftest`, et rien ne les lance avec :\n' +
				r.autotestsNonLances.map((f) => `  node scripts/${f} --selftest`).join('\n') +
				'\n  Ajouter `node scripts/<fichier> --selftest && ` en tête de leur script npm.',
		);
	}
	if (r.sansEpreuve.length) {
		fautes.push(
			'ces contrôles n’ont pas de `--selftest` — un contrôle prouve qu’il refuse (#3452) :\n' +
				r.sansEpreuve.map((f) => `  scripts/${f}`).join('\n') +
				'\n  Lui écrire un cas fautif et un cas sain (`lib-autotest.mjs`).',
		);
	}
	if (r.dispensesPerimees.length) {
		fautes.push(
			'ces dispenses d’autotest ne servent plus (fichier disparu, ou autotest écrit) :\n' +
				r.dispensesPerimees.map((f) => `  ${f}`).join('\n') +
				'\n  Retirer la ligne de `check-ci-complete.regles.mjs`.',
		);
	}
	if (r.bibliothequesSansGarde.length) {
		fautes.push(
			'ces bibliothèques répondent à `--selftest` même importées — elles joueraient leur\n' +
				'  autotest à la place de celui du contrôle qui les importe, puis sortiraient en 0 :\n' +
				r.bibliothequesSansGarde.map((f) => `  scripts/${f}`).join('\n') +
				'\n  Garder par `lanceDirectement(import.meta.url) &&` (`lib-autotest.mjs`).',
		);
	}
	if (fautes.length) {
		console.error('\n✗ lint:ci —\n\n' + fautes.join('\n\n') + '\n');
		process.exit(1);
	}
	console.log(
		`✓ lint:ci — ${r.declares.length} contrôle(s) déclaré(s), tous lancés par une commande ` +
			`vivante (${r.commandes.length} lue(s), ${Object.keys(EXCEPTIONS).length} exception(s)) ; ` +
			`autotests lancés ; ${SANS_EPREUVE.length} contrôle(s) encore sans épreuve (#3452).`,
	);
}
