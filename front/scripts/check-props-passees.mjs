#!/usr/bin/env node
/**
 * Garde-fou : une prop de composant (`export let`) que **plus aucun appelant ne
 * passe** est refusée (#3460, 13/12/2026).
 *
 * ## Pourquoi il existe
 *
 * L'audit du 13/12/2026 a trouvé dix props qui n'étaient nommées que dans le
 * composant qui les déclarait — `fermetureAuFond` de `Modale`, `canRespond` de
 * `Reponses`, `verrouMaj` de `ChampMotDePasse`… Chacune garde une branche que
 * rien n'exerce, et deux commentaires racontaient encore le retrait de leur
 * dernier appel. `svelte-check` ne le voit pas (une prop facultative jamais
 * passée est légale), `lint:exports-morts` non plus (il lit les exports de
 * module, pas les props), et ESLint a `no-unused-vars` éteint.
 *
 * 🔴 Une prop morte n'est pas inoffensive : elle **affirme** une variante que
 * l'écran n'offre plus, et la branche qu'elle garde vieillit sans qu'aucun test
 * ne la parcoure.
 *
 * ## Ce que « passée » veut dire
 *
 * Pour chaque composant de `src/lib/components/`, on relève ses appels dans
 * tout `src/` : une balise `<Nom …>` dont `Nom` est l'import par défaut du
 * fichier `.svelte` (chemin `#lib/…` ou relatif), ou le paramètre d'un
 * snippet de `ChargementDiffere` qui porte le nom d'un composant chargé par
 * `import()`. Une prop est passée si un appel la nomme : `prop=…`, `{prop}`,
 * `bind:prop`, ou l'attribut nu (`edition`).
 *
 * ## Ce qui est SAUTÉ, et pourquoi
 *
 * Le contrôle peut manquer une prop morte, il ne doit jamais en accuser une
 * vivante (leçon de C16 : un contrôle qui crie sur du légitime finit désarmé).
 * Un composant est donc sauté, en entier, dès qu'un appel échappe à la lecture :
 *
 * - **passé par étalement** (`<Nom {...props}>`) — les clés de l'objet ne se
 *   lisent pas dans le balisage ;
 * - **employé autrement qu'en balise** : `this={Nom}` (`svelte:component`), un
 *   import dans un `.ts` (`mount(Confirmation, { props })`), un `import()` que
 *   rien ne relie à une balise (la table des onglets d'administration).
 *
 * Un composant sans aucun appel n'est pas jugé ici : c'est un composant mort,
 * pas une prop morte.
 *
 * ## Plafond
 *
 * Les candidates qu'on n'a pas encore confirmées une à une restent dans
 * `PLAFOND`, NOMMÉES par composant. Une candidate hors de la liste fait échouer
 * (une prop neuve jamais passée) ; une entrée de la liste qui n'est plus
 * candidate fait échouer aussi (le plafond ne remonte pas : on l'efface). La
 * liste ne fait que décroître.
 *
 * ## Cas zéro
 *
 * Moins de `COMPOSANTS_MINIMUM` composants lus, moins de `APPELS_MINIMUM` balises
 * attribuées, ou moins de `JUGES_MINIMUM` composants jugés (un relevé qui saute
 * presque tout ne prouve rien) rend INCONNU (code 2) — jamais ✓.
 *
 * Usage : node scripts/check-props-passees.mjs [--selftest]
 */
import { readFileSync } from 'node:fs';
import { relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fichiersSources } from './lib-source-unique.mjs';
import { bilan, candidates, comparer, relever } from './lib-props-passees.mjs';
import { PLAFOND } from './check-props-passees.plafond.mjs';

const COMPOSANTS_MINIMUM = 200;
const APPELS_MINIMUM = 1000;
const JUGES_MINIMUM = 300;

/** Le relevé est-il trop mince pour conclure ? PURE. */
export const insuffisant = (lus, appels, juges) =>
	lus < COMPOSANTS_MINIMUM || appels < APPELS_MINIMUM || juges < JUGES_MINIMUM;

function selftest() {
	let ko = 0;
	const verifier = (nom, obtenu, attendu) => {
		const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
		if (!ok) ko++;
		console.log(
			`${ok ? 'PASS' : 'ÉCHEC'}  ${nom} → ${JSON.stringify(obtenu)} (attendu ${JSON.stringify(attendu)})`,
		);
	};
	const A = 'lib/components/A.svelte';
	const compA =
		'<script lang="ts">\n\texport let titre = "";\n\texport let mort = true;\n</script>';
	const appel = (balise, script = "import A from '#lib/components/A.svelte';") =>
		`<script lang="ts">\n\t${script}\n</script>\n${balise}`;
	const juger = (autres) => candidates(relever({ [A]: compA, ...autres }).composants);

	//  🔴 LE CAS FAUTIF : la prop que personne ne passe.
	verifier('prop jamais passée : relevée', juger({ 'routes/p.svelte': appel('<A titre="x" />') }), {
		'A.svelte': ['mort'],
	});
	verifier(
		'raccourci, bind: et attribut nu : passées',
		juger({
			'routes/p.svelte': appel('<A {titre} />'),
			'routes/q.svelte': appel('<A bind:mort />'),
		}),
		{},
	);
	verifier(
		'attribut nu sans valeur : passé',
		juger({ 'routes/p.svelte': appel('<A titre mort />') }),
		{},
	);
	verifier(
		'expression avec > et => : la balise ne se coupe pas',
		juger({
			'routes/p.svelte': appel(
				'<A titre={l.length > 0 ? "a" : "b"} on:x={() => f()}\n\tmort={a > b} />',
			),
		}),
		{},
	);
	verifier(
		'valeur entre guillemets avec accolades : un seul attribut',
		juger({ 'routes/p.svelte': appel('<A titre="{uid}-mort" />') }),
		{ 'A.svelte': ['mort'] },
	);
	verifier(
		'directive on:mort : pas une prop',
		juger({ 'routes/p.svelte': appel('<A titre="x" on:mort={f} />') }),
		{ 'A.svelte': ['mort'] },
	);
	verifier(
		'cité dans un commentaire : pas un appel',
		juger({ 'routes/p.svelte': appel('<!-- <A mort /> -->\n<A titre="x" />') }),
		{ 'A.svelte': ['mort'] },
	);
	verifier(
		'import relatif : résolu',
		juger({ 'lib/components/B.svelte': appel('<A titre="x" />', "import A from './A.svelte';") }),
		{ 'A.svelte': ['mort'] },
	);
	verifier(
		'étalement : composant sauté',
		juger({ 'routes/p.svelte': appel('<A titre="x" {...reste} />') }),
		{},
	);
	verifier(
		'svelte:component this={A} : composant sauté',
		juger({
			'routes/p.svelte': appel('<A titre="x" />\n<svelte:component this={A} {...p} />'),
		}),
		{},
	);
	verifier(
		'annotation de type pour bind:this : composant jugé',
		juger({
			'routes/p.svelte': appel(
				'<A bind:this={ref} titre="x" />',
				"import A from '#lib/components/A.svelte';\n\tlet ref: A | null = null;",
			),
		}),
		{ 'A.svelte': ['mort'] },
	);
	verifier(
		'nom passé en valeur ({ cle: A }) : composant sauté',
		juger({
			'routes/p.svelte': appel(
				'<A titre="x" />',
				"import A from '#lib/components/A.svelte';\n\tconst table = { cle: A };",
			),
		}),
		{},
	);
	verifier(
		'importé par un module .ts : composant sauté',
		juger({
			'routes/p.svelte': appel('<A titre="x" />'),
			'lib/m.ts': "import A from '#lib/components/A.svelte';\nmount(A, { props });",
		}),
		{},
	);
	const differe = (snippet) =>
		appel(
			`<ChargementDiffere charger={() => import('#lib/components/A.svelte')}>\n\t{#snippet contenu(${snippet})}\n\t\t<${snippet} titre="x" />\n\t{/snippet}\n</ChargementDiffere>`,
			'',
		);
	verifier('import() relié par le snippet : jugé', juger({ 'routes/p.svelte': differe('A') }), {
		'A.svelte': ['mort'],
	});
	verifier(
		'import() sans balise reliée : composant sauté',
		juger({ 'routes/p.svelte': differe('Onglet') }),
		{},
	);
	verifier(
		'snippet entre les balises : passé',
		juger({
			'routes/p.svelte': appel('<A titre="x">\n\t{#snippet mort()}…{/snippet}\n</A>'),
		}),
		{},
	);
	verifier('composant sans appel : pas jugé', juger({}), {});
	verifier(
		'bilan : jugé, sans appel, sauté par raison',
		bilan(
			relever({
				[A]: compA,
				'lib/components/B.svelte': compA,
				'lib/components/C.svelte': compA,
				'routes/p.svelte': appel(
					'<A titre="x" />\n<B {...p} />',
					"import A from '#lib/components/A.svelte';\n\timport B from '#lib/components/B.svelte';",
				),
			}).composants,
		),
		{ juges: 1, sansAppel: 1, raisons: { étalé: 1 } },
	);
	verifier(
		'cas zéro : trop peu de composants JUGÉS, INCONNU',
		insuffisant(COMPOSANTS_MINIMUM, APPELS_MINIMUM, JUGES_MINIMUM - 1),
		true,
	);
	verifier(
		'relevé suffisant : conclut',
		insuffisant(COMPOSANTS_MINIMUM, APPELS_MINIMUM, JUGES_MINIMUM),
		false,
	);
	verifier(
		'plafond : la candidate neuve et l’entrée périmée',
		comparer({ 'A.svelte': ['mort'] }, { 'A.svelte': ['ancienne'] }),
		{ neuves: ['A.svelte › mort'], perimees: ['A.svelte › ancienne'] },
	);
	verifier('plafond tenu : rien', comparer({ 'A.svelte': ['mort'] }, { 'A.svelte': ['mort'] }), {
		neuves: [],
		perimees: [],
	});
	console.log(ko ? `== ${ko} ÉCHEC(S) ==` : '== TOUS OK ==');
	return ko ? 1 : 0;
}

if (process.argv.includes('--selftest')) process.exit(selftest());

const SRC = fileURLToPath(new URL('../src/', import.meta.url));
const fichiers = {};
for (const f of fichiersSources(SRC, ['.svelte', '.ts']))
	fichiers[relative(SRC, f).split('\\').join('/')] = readFileSync(f, 'utf8');
const { composants, appels } = relever(fichiers);
const b = bilan(composants);
const ventilation = Object.entries(b.raisons)
	.map(([r, n]) => `${r} ${n}`)
	.join(', ');
const lus = `${composants.size} composants (${b.juges} jugés, ${b.sansAppel} sans appel ; sautés : ${ventilation}), ${appels} appels`;
if (insuffisant(composants.size, appels, b.juges)) {
	console.error(
		`? INCONNU : ${lus} — minimum ${COMPOSANTS_MINIMUM} composants, ${APPELS_MINIMUM} appels, ` +
			`${JUGES_MINIMUM} jugés : le relevé ne prouve rien.`,
	);
	process.exit(2);
}
const { neuves, perimees } = comparer(candidates(composants), PLAFOND);
for (const n of neuves)
	console.error(
		`✗ ${n} : prop déclarée, jamais passée par aucun appelant. La retirer avec la ` +
			'branche qu’elle garde, ou la passer là où elle manque (#3460).',
	);
for (const p of perimees)
	console.error(
		`✗ ${p} : n’est plus candidate — l’effacer de check-props-passees.plafond.mjs ` +
			'(le plafond ne fait que décroître).',
	);
if (neuves.length || perimees.length) {
	console.error(`\nRelevé : ${lus}.`);
	process.exit(1);
}
const plafonnees = Object.values(PLAFOND).flat().length;
console.log(`✓ Props passées : ${lus} ; ${plafonnees} candidate(s) au plafond.`);
