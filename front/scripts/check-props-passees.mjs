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
import { autotest } from './lib-autotest.mjs';
import { PLAFOND } from './check-props-passees.regles.mjs';

const COMPOSANTS_MINIMUM = 200;
const APPELS_MINIMUM = 1000;
const JUGES_MINIMUM = 300;

/** Le relevé est-il trop mince pour conclure ? PURE. */
export const insuffisant = (lus, appels, juges) =>
	lus < COMPOSANTS_MINIMUM || appels < APPELS_MINIMUM || juges < JUGES_MINIMUM;

function selftest() {
	const { verifier, fin } = autotest('lint:props-passees', () => null);
	const A = 'lib/components/A.svelte';
	const compA =
		'<script lang="ts">\n\texport let titre = "";\n\texport let mort = true;\n</script>';
	const appel = (balise, script = "import A from '#lib/components/A.svelte';") =>
		`<script lang="ts">\n\t${script}\n</script>\n${balise}`;
	const juger = (autres) => candidates(relever({ [A]: compA, ...autres }).composants);

	//  🔴 LE CAS FAUTIF : la prop que personne ne passe.
	verifier(
		'prop jamais passée : relevée',
		{
			'A.svelte': ['mort'],
		},
		juger({ 'routes/p.svelte': appel('<A titre="x" />') }),
	);
	verifier(
		'raccourci, bind: et attribut nu : passées',
		{},
		juger({
			'routes/p.svelte': appel('<A {titre} />'),
			'routes/q.svelte': appel('<A bind:mort />'),
		}),
	);
	verifier(
		'attribut nu sans valeur : passé',
		{},
		juger({ 'routes/p.svelte': appel('<A titre mort />') }),
	);
	verifier(
		'expression avec > et => : la balise ne se coupe pas',
		{},
		juger({
			'routes/p.svelte': appel(
				'<A titre={l.length > 0 ? "a" : "b"} on:x={() => f()}\n\tmort={a > b} />',
			),
		}),
	);
	//  #3510 : l'apostrophe d'un commentaire ouvrait une « chaîne » jamais refermée, et
	//  `onAnnule` d'`InvitePoint`, passée juste après, était accusée de mort.
	for (const [quoi, balise] of [
		['//', "<A titre={async () => {\n\t// avant d'entrer\n\tf();\n}}\n\tmort={g} />"],
		['/* */', "<A titre={() => /* c'est dit */ f()} mort />"],
	]) {
		verifier(
			`apostrophe dans un commentaire ${quoi} : la prop suivante reste lue`,
			{},
			juger({
				'routes/p.svelte': appel(balise),
			}),
		);
	}
	verifier(
		'valeur entre guillemets avec accolades : un seul attribut',
		{ 'A.svelte': ['mort'] },
		juger({ 'routes/p.svelte': appel('<A titre="{uid}-mort" />') }),
	);
	verifier(
		'directive on:mort : pas une prop',
		{ 'A.svelte': ['mort'] },
		juger({ 'routes/p.svelte': appel('<A titre="x" on:mort={f} />') }),
	);
	verifier(
		'cité dans un commentaire : pas un appel',
		{ 'A.svelte': ['mort'] },
		juger({ 'routes/p.svelte': appel('<!-- <A mort /> -->\n<A titre="x" />') }),
	);
	verifier(
		'import relatif : résolu',
		{ 'A.svelte': ['mort'] },
		juger({ 'lib/components/B.svelte': appel('<A titre="x" />', "import A from './A.svelte';") }),
	);
	verifier(
		'étalement : composant sauté',
		{},
		juger({ 'routes/p.svelte': appel('<A titre="x" {...reste} />') }),
	);
	verifier(
		'svelte:component this={A} : composant sauté',
		{},
		juger({
			'routes/p.svelte': appel('<A titre="x" />\n<svelte:component this={A} {...p} />'),
		}),
	);
	verifier(
		'annotation de type pour bind:this : composant jugé',
		{ 'A.svelte': ['mort'] },
		juger({
			'routes/p.svelte': appel(
				'<A bind:this={ref} titre="x" />',
				"import A from '#lib/components/A.svelte';\n\tlet ref: A | null = null;",
			),
		}),
	);
	verifier(
		'nom passé en valeur ({ cle: A }) : composant sauté',
		{},
		juger({
			'routes/p.svelte': appel(
				'<A titre="x" />',
				"import A from '#lib/components/A.svelte';\n\tconst table = { cle: A };",
			),
		}),
	);
	verifier(
		'importé par un module .ts : composant sauté',
		{},
		juger({
			'routes/p.svelte': appel('<A titre="x" />'),
			'lib/m.ts': "import A from '#lib/components/A.svelte';\nmount(A, { props });",
		}),
	);
	const differe = (snippet) =>
		appel(
			`<ChargementDiffere charger={() => import('#lib/components/A.svelte')}>\n\t{#snippet contenu(${snippet})}\n\t\t<${snippet} titre="x" />\n\t{/snippet}\n</ChargementDiffere>`,
			'',
		);
	verifier(
		'import() relié par le snippet : jugé',
		{
			'A.svelte': ['mort'],
		},
		juger({ 'routes/p.svelte': differe('A') }),
	);
	verifier(
		'import() sans balise reliée : composant sauté',
		{},
		juger({ 'routes/p.svelte': differe('Onglet') }),
	);
	verifier(
		'snippet entre les balises : passé',
		{},
		juger({
			'routes/p.svelte': appel('<A titre="x">\n\t{#snippet mort()}…{/snippet}\n</A>'),
		}),
	);
	verifier('composant sans appel : pas jugé', {}, juger({}));
	verifier(
		'bilan : jugé, sans appel, sauté par raison',
		{ juges: 1, sansAppel: 1, raisons: { étalé: 1 } },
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
	);
	verifier(
		'cas zéro : trop peu de composants JUGÉS, INCONNU',
		true,
		insuffisant(COMPOSANTS_MINIMUM, APPELS_MINIMUM, JUGES_MINIMUM - 1),
	);
	verifier(
		'relevé suffisant : conclut',
		false,
		insuffisant(COMPOSANTS_MINIMUM, APPELS_MINIMUM, JUGES_MINIMUM),
	);
	verifier(
		'plafond : la candidate neuve et l’entrée périmée',
		{ neuves: ['A.svelte › mort'], perimees: ['A.svelte › ancienne'] },
		comparer({ 'A.svelte': ['mort'] }, { 'A.svelte': ['ancienne'] }),
	);
	verifier(
		'plafond tenu : rien',
		{
			neuves: [],
			perimees: [],
		},
		comparer({ 'A.svelte': ['mort'] }, { 'A.svelte': ['mort'] }),
	);
	fin();
}

if (process.argv.includes('--selftest')) selftest();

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
		`✗ ${p} : n’est plus candidate — l’effacer de check-props-passees.regles.mjs ` +
			'(le plafond ne fait que décroître).',
	);
if (neuves.length || perimees.length) {
	console.error(`\nRelevé : ${lus}.`);
	process.exit(1);
}
const plafonnees = Object.values(PLAFOND).flat().length;
console.log(`✓ Props passées : ${lus} ; ${plafonnees} candidate(s) au plafond.`);
