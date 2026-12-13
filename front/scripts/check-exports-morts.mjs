#!/usr/bin/env node
/**
 * Garde-fou : un export de `#lib` sans **appelant de production** est refusé (#1577,
 * 02/10/2026 ; résolu par MODULE depuis #3457, 13/12/2026).
 *
 * ## Pourquoi il existe
 *
 * Dix exports sans aucun appelant ont été trouvés le 02/10/2026 — et un audit
 * précédent (#550) en avait déjà fermé soixante-quatorze. Le défaut revient parce que
 * rien ne le voit : `tsc` ne signale pas un export inutilisé, et ESLint a
 * `no-unused-vars` éteint. `lint:client-appele` fait ce travail pour les méthodes du
 * client d'API ; celui-ci fait le même relevé pour tout le reste de `src/lib`.
 *
 * 🔴 Un export mort n'est pas inoffensif : il **affirme** un garde-fou ou un usage qui
 * n'existe plus. `STATUTS_TESTES` disait être lue par `lint:statuts` (elle ne l'était
 * plus), `GESTES` se disait « ce que le garde-fou parcourt » quand le garde-fou lisait
 * le TEXTE du fichier (#3457).
 *
 * ## Ce que « appelant » veut dire
 *
 * La règle vit dans `lib-exports-morts.mjs` (son en-tête) : un fichier de `src/` qui
 * atteint le module — import direct ou à travers un baril — et nomme l'export, ou le
 * module lui-même. **Un réexport ne compte pas** — le relevé par NOM d'avant #3457
 * comptait `batimentsCibles` vivant sur ses deux réexports. **Un contrôle ne compte pas
 * non plus** : un export que seuls un script, un e2e ou un test de l'API lisent se
 * déclare ci-dessous, nommément, avec le contrôle qui le lit.
 *
 * ## Les deux listes
 *
 * - `LUS_PAR_UN_CONTROLE` — un export qu'un contrôle lit À DESSEIN (une borne qu'un e2e
 *   éprouve, une table qu'un lint parcourt). L'entrée nomme le contrôle ; elle échoue
 *   si l'export disparaît, gagne un appelant de production, ou si le contrôle ne le cite
 *   plus.
 * - `DETTE` — les exports et réexports sans appelant relevés le 13/12/2026 hors du lot #3457, à
 *   retirer. Elle ne peut que DÉCROÎTRE : `PLAFOND_DETTE` est sa taille, une entrée
 *   résolue fait échouer tant qu'on ne la retire pas et n'abaisse pas le plafond.
 *
 * ## Cas zéro
 *
 * Aucun export lu, ou un corpus trop mince, rend INCONNU (code 2) — jamais ✓.
 *
 * Usage : node scripts/check-exports-morts.mjs [--selftest]
 *         node scripts/check-exports-morts.mjs --racine <dossier front>   (relevé d'un autre arbre)
 */
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	declarationsPerimees,
	exportsDeclares,
	exportsSansAppelant,
	fautesDeLaDette,
	modulesReexportes,
	nomsReexportes,
} from './lib-exports-morts.mjs';

/** `module#export` → { controle, raison, depuis }. */
const LUS_PAR_UN_CONTROLE = {
	'src/lib/entites/types.ts#SECTIONS_LIBELLE_ABANDONNE': {
		controle: 'scripts/check-vocabulaire-ecran.mjs',
		raison: 'les intitulés de section abandonnés, que le lint refuse à l’écran (il lit la table)',
		depuis: '13/12/2026',
	},
	'src/lib/i18n/contexte.ts#contexteDe': {
		controle: 'scripts/lib-contextes.mjs',
		raison:
			'la découpe d’une clé à contexte, écrite à côté de `sansContexte` que le rendu emploie : ' +
			'lint:catalogue lit le contexte par la même expression, sans la recopier',
		depuis: '13/12/2026',
	},
	'src/lib/fetes.ts#LONGUEUR_MAX_MESSAGE': {
		controle: 'e2e/message-fete.spec.ts',
		raison: 'la longueur que le message d’une fête ne dépasse pas, éprouvée par l’e2e',
		depuis: '13/12/2026',
	},
	'src/lib/notations.ts#RENDU_COMMENTAIRE': {
		controle: 'scripts/tables-clients.registre.mjs',
		raison: 'règle de lecture publiée aux apps par le registre des tables clientes',
		depuis: '13/12/2026',
	},
};

/** Relevés le 13/12/2026 (audit, #3457), hors du lot : à retirer, jamais à allonger. */
const DETTE = {
	'src/lib/apercu-lecture.ts#LireApercu': 'réexport que personne n’emprunte (apercu-serveur.ts)',
	'src/lib/api/index.ts#EcartFusion': 'réexport que personne n’emprunte (api/affaires-liees.ts)',
	'src/lib/api/index.ts#PersonneConcernee': 'réexport que personne n’emprunte (idem)',
	'src/lib/api/index.ts#ResultatConciliation': 'réexport que personne n’emprunte (idem)',
	'src/lib/api/types.ts#FluxProchain': 'réexport que personne n’emprunte (api/types-flux.ts)',
	'src/lib/tickets.ts#ModeSaisiPour': 'réexport que personne n’emprunte (saisi-pour.ts)',
	'src/lib/archives.ts#TITRE_HISTORIQUE': 'cité seulement par un cas d’autotest de lint:archives',
	'src/lib/entites/types.ts#divergence': 'aucun appelant, le mot ne vit que dans des commentaires',
	'src/lib/stores/auth.ts#isAuthenticated': 'cité seulement par l’en-tête de lint:gardes-auth',
	'src/lib/tickets.ts#STATUTS_ETUDE_OUVERTE': 'homonyme côté API seulement (models/tickets.py)',
};
const PLAFOND_DETTE = 10;

function fichiers(dossier, extensions, acc = []) {
	for (const e of readdirSync(dossier)) {
		if (e === 'node_modules' || e === '.svelte-kit') continue;
		const chemin = join(dossier, e);
		if (statSync(chemin).isDirectory()) fichiers(chemin, extensions, acc);
		else if (extensions.some((x) => e.endsWith(x))) acc.push(chemin);
	}
	return acc;
}

function selftest() {
	let ko = 0;
	const verifier = (nom, obtenu, attendu) => {
		const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
		if (!ok) ko++;
		console.log(
			`${ok ? 'PASS' : 'ÉCHEC'}  ${nom} → ${JSON.stringify(obtenu)} (attendu ${JSON.stringify(attendu)})`,
		);
	};
	/** Un arbre fictif : `lib` = modules de `#lib` ; `ecrans` = le reste de `src/`. */
	const releve = (lib, ecrans = {}, controles = {}) =>
		exportsSansAppelant(lib, { ...lib, ...ecrans }, controles).sansAppelant.map(
			(e) =>
				`${e.reexport ? 'réexport ' : ''}${e.nom}${e.citePar.length ? ` <${e.citePar.join(',')}>` : ''}`,
		);
	const ECRAN = (imp) => ({ 'src/routes/+page.svelte': `<script>${imp}</script>` });

	//  🔴 LES CAS FAUTIFS DE #3457.
	verifier(
		'réexporté par un baril, sans importeur : refusé',
		releve({
			'src/lib/arbre.ts': 'export function batimentsCibles() {}',
			'src/lib/utils.ts': "export { batimentsCibles } from '#lib/arbre.ts';",
		}),
		['batimentsCibles', 'réexport batimentsCibles'],
	);
	verifier(
		'chemin de réexport que plus personne n’emprunte : refusé, l’original vivant',
		releve(
			{
				'src/lib/p/arbre.ts': 'export const A = 1;\nexport const B = 2;',
				'src/lib/utils.ts': "export { A, B } from '#lib/p/arbre.ts';",
			},
			{
				'src/routes/a.svelte': "<script>import { A, B } from '#lib/p/arbre.ts';</script>",
				'src/routes/b.svelte': "<script>import { A } from '#lib/utils.ts';</script>",
			},
		),
		['réexport B'],
	);
	verifier(
		'importé par le seul autotest d’un lint : sans appelant, le lint nommé',
		releve(
			{ 'src/lib/t.ts': 'export function premierNiveauDe() {}' },
			{},
			{
				'scripts/check-t.mjs': "import { premierNiveauDe } from '../src/lib/t.ts';",
			},
		),
		['premierNiveauDe <scripts/check-t.mjs>'],
	);
	verifier(
		'homonyme dans un écran qui n’atteint pas le module : refusé',
		releve(
			{ 'src/lib/gestes.ts': 'export const GESTES = [];' },
			{
				'src/routes/+page.svelte': '<script>const GESTES = 1; GESTES;</script>',
			},
		),
		['GESTES'],
	);
	verifier(
		'cité dans une docstring Python : sans appelant',
		releve({ 'src/lib/a.ts': 'export const X = 1;' }, {}, { '../api/tests/t.py': '"""X"""' }),
		['X <../api/tests/t.py>'],
	);
	verifier(
		'cité seulement dans un commentaire : refusé',
		releve(
			{ 'src/lib/a.ts': 'export const X = 1;' },
			ECRAN("// X\nimport { Y } from '#lib/a.ts';"),
		),
		['X'],
	);
	//  ── Les vivants ───────────────────────────────────────────────────────────
	verifier(
		'importé par un écran : accepté',
		releve(
			{ 'src/lib/a.ts': 'export function f() {}' },
			ECRAN("import { f } from '#lib/a.ts'; f();"),
		),
		[],
	);
	verifier(
		'importé À TRAVERS un baril, de proche en proche : accepté',
		releve(
			{
				'src/lib/p/arbre.ts': 'export const X = 1;',
				'src/lib/p/index.ts': "export * from './arbre';",
				'src/lib/api/index.ts': "export type { X } from '#lib/p/index.ts';",
			},
			ECRAN("import type { X } from '#lib/api/index.ts';"),
		),
		[],
	);
	verifier(
		'homonymes dans deux modules : jugés séparément',
		releve(
			{ 'src/lib/a.ts': 'export const N = 1;', 'src/lib/b.ts': 'export const N = 2;' },
			ECRAN("import { N } from '#lib/a.ts';"),
		),
		['N'],
	);
	verifier(
		'import relatif sans extension, entre modules : accepté',
		releve(
			{
				'src/lib/p/a.ts': 'export const X = 1;',
				'src/lib/p/b.ts': "import { X } from './a'; export const Y = X;",
			},
			ECRAN("import { Y } from '#lib/p/b.ts';"),
		),
		[],
	);
	verifier(
		'import dynamique : accepté',
		releve(
			{ 'src/lib/a.ts': 'export const C = 1;' },
			ECRAN("const { C } = await import('#lib/a.ts');"),
		),
		[],
	);
	verifier(
		'usage dans son propre fichier : export superflu, pas mort',
		releve({ 'src/lib/a.ts': 'export function f() {}\nf();' }),
		[],
	);
	verifier(
		'un nom plus long ne couvre pas le plus court (mot entier)',
		releve(
			{ 'src/lib/a.ts': 'export function fmt2d() {}' },
			ECRAN("import { fmt2dx } from '#lib/a.ts';"),
		),
		['fmt2d'],
	);
	verifier(
		'type + valeur de même nom : un seul export, aucun appelant',
		releve({ 'src/lib/a.ts': 'export type T = 1;\nexport const T = 1;' }),
		['T'],
	);
	verifier(
		'formes de déclaration : async, class, enum, interface, type, let',
		exportsDeclares(
			'export async function a() {}\nexport class B {}\nexport enum C {}\nexport interface D {}\nexport type E = 1;\nexport let F = 1;',
		),
		['a', 'B', 'C', 'D', 'E', 'F'],
	);
	verifier(
		'un export par défaut n’est pas relevé',
		exportsDeclares('export default function () {}'),
		[],
	);
	verifier(
		'un baril multi-ligne est lu comme réexport',
		modulesReexportes("export {\n\ta,\n\ttype B,\n} from '#lib/p/index.ts';"),
		['#lib/p/index.ts'],
	);
	verifier(
		'noms réexportés : `type`, `as`, et `export *` qui ne nomme rien',
		nomsReexportes("export { a, type B, c as d } from './x';\nexport * from './y';"),
		['a', 'B', 'd'],
	);
	verifier('cas zéro : aucun module', releve({}), []);
	//  ── Les déclarations ──────────────────────────────────────────────────────
	const sans = [{ chemin: 'a.ts', nom: 'X', citePar: ['scripts/c.mjs'] }];
	const decl = (controle) => ({ 'a.ts#X': { controle } });
	verifier(
		'déclaration qui sert : conservée',
		declarationsPerimees(decl('scripts/c.mjs'), sans, new Set(['a.ts#X'])),
		[],
	);
	verifier(
		'le contrôle nommé ne le cite plus : relevée',
		declarationsPerimees(decl('scripts/d.mjs'), sans, new Set(['a.ts#X'])),
		['a.ts#X : scripts/d.mjs ne le cite plus'],
	);
	verifier(
		'il a gagné un appelant de production : relevée',
		declarationsPerimees(decl('scripts/c.mjs'), [], new Set(['a.ts#X'])),
		['a.ts#X : il a un appelant de production'],
	);
	verifier(
		'l’export a disparu : relevée',
		declarationsPerimees(decl('scripts/c.mjs'), [], new Set()),
		['a.ts#X : l’export n’existe plus'],
	);
	//  ── La dette : elle ne peut que décroître ────────────────────────────────────
	const reste = [{ chemin: 'a.ts', nom: 'X', citePar: [] }];
	verifier('dette tenue, plafond égal : rien', fautesDeLaDette({ 'a.ts#X': 'r' }, 1, reste), []);
	verifier(
		'entrée de dette résolue : refusée',
		fautesDeLaDette({ 'a.ts#X': 'r', 'a.ts#Y': 'r' }, 2, reste),
		['DETTE a.ts#Y : résolue (retiré ou appelé) — retirer l’entrée, abaisser PLAFOND_DETTE'],
	);
	verifier(
		'plafond au-dessus de la liste : refusé',
		fautesDeLaDette({ 'a.ts#X': 'r' }, 2, reste).length,
		1,
	);
	console.log(ko ? `== ${ko} ÉCHEC(S) ==` : '== TOUS OK ==');
	return ko ? 1 : 0;
}

if (process.argv.includes('--selftest')) process.exit(selftest());

const MOI = fileURLToPath(import.meta.url);
const i = process.argv.indexOf('--racine');
const FRONT = resolve(i > 0 ? process.argv[i + 1] : fileURLToPath(new URL('..', import.meta.url)));
const rel = (f) => relative(FRONT, f).split(sep).join('/');
const lire = (liste) => Object.fromEntries(liste.map((f) => [rel(f), readFileSync(f, 'utf8')]));

const lib = lire(fichiers(join(FRONT, 'src', 'lib'), ['.ts']));
const production = lire(fichiers(join(FRONT, 'src'), ['.ts', '.svelte', '.js']));
const controles = lire(
	[
		...fichiers(join(FRONT, 'e2e'), ['.ts']),
		...fichiers(join(FRONT, 'scripts'), ['.mjs']),
		...fichiers(join(FRONT, '..', 'api', 'tests'), ['.py']),
	].filter((f) => resolve(f) !== MOI && !f.endsWith('lib-exports-morts.mjs')),
);
const lus = Object.keys(production).length + Object.keys(controles).length;
const { total, sansAppelant } = exportsSansAppelant(lib, production, controles);

//  🔴 CAS ZÉRO — un relevé qui ne lit rien rend « aucun mort ».
if (total < 300 || lus < 400) {
	console.error(
		`\n⚠️  INCONNU — ${total} export(s) relevé(s), ${lus} fichier(s) lu(s) : le relevé n'a rien lu.\n`,
	);
	process.exit(2);
}

const existants = new Set(
	Object.entries(lib).flatMap(([c, s]) => exportsDeclares(s).map((n) => `${c}#${n}`)),
);
const fautes = declarationsPerimees(LUS_PAR_UN_CONTROLE, sansAppelant, existants);
fautes.push(...fautesDeLaDette(DETTE, PLAFOND_DETTE, sansAppelant));
const refuses = sansAppelant.filter(
	(e) => !(`${e.chemin}#${e.nom}` in LUS_PAR_UN_CONTROLE) && !(`${e.chemin}#${e.nom}` in DETTE),
);

if (fautes.length)
	console.error(
		'\n✗ lint:client-appele (exports morts) — déclarations à reprendre :\n\n  ' +
			fautes.join('\n  ') +
			'\n',
	);
if (refuses.length)
	console.error(
		`\n✗ lint:client-appele (exports morts) — ${refuses.length} export(s) de #lib sans appelant de production (#1577, #3457) :\n\n  ` +
			refuses
				.map(
					(e) =>
						`${e.chemin}#${e.nom}${e.citePar.length ? `  — lu par ${e.citePar.join(', ')}` : ''}`,
				)
				.join('\n  ') +
			'\n\n  Un réexport n’est pas un usage, un contrôle n’est pas un appelant de production.\n' +
			'  Supprimer l’export (et son autotest), ou le réexport que plus personne n’emprunte —\n' +
			'  repointer ses importeurs vers le module d’origine ; s’il n’est lu que par un contrôle\n' +
			'  À DESSEIN, le déclarer dans LUS_PAR_UN_CONTROLE (scripts/check-exports-morts.mjs), contrôle nommé.\n',
	);
if (fautes.length || refuses.length) process.exit(1);

console.log(
	`✓ Exports de #lib : ${total} déclaré(s), chacun appelé en production — ` +
		`${Object.keys(LUS_PAR_UN_CONTROLE).length} lu(s) par un contrôle, déclaré(s) ; ` +
		`dette ${Object.keys(DETTE).length}/${PLAFOND_DETTE} (${lus} fichiers lus).`,
);
