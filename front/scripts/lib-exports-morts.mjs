/**
 * Les fonctions PURES de `check-exports-morts.mjs` : quels exports de `#lib` ont un
 * appelant de PRODUCTION, résolu par MODULE (#3457).
 *
 * ## Ce que « appelant de production » veut dire
 *
 * L'export `X` du module `M` vit si :
 *
 * - un fichier de `src/` autre que `M` **atteint** `M` — il l'importe, statiquement ou
 *   par `import()`, directement ou à travers un baril (`export * from`,
 *   `export { … } from`, suivis de proche en proche) — **et** porte le mot `X` hors de
 *   ses commentaires et de ses instructions de réexport ;
 * - ou `M` emploie `X` lui-même (un type d'argument, un appel interne) : un export
 *   superflu, pas un export mort — autre question.
 *
 * 🔴 **Un réexport n'est pas un usage.** `utils.ts` réexportait dix noms des périmètres
 * « pour que les pages n'aient pas à changer » ; cinq n'avaient plus aucun importeur par
 * ce chemin, et `batimentsCibles` n'avait plus que ses deux réexports — le relevé par nom
 * le comptait vivant (#3457).
 *
 * 🔴 **Un contrôle n'est pas un appelant de production.** Un export que seuls lisent un
 * script, un e2e ou un test de l'API se DÉCLARE, nommément, avec le contrôle qui le lit
 * (`LUS_PAR_UN_CONTROLE` du contrôle) : `premierNiveauDe` n'avait pour appelant que
 * l'autotest de `lint:teinte`, et `GESTES` passait par homonymie avec une variable du
 * script qui lit `gestes.ts` comme du texte (#3457).
 *
 * ⚠️ La règle penche du côté qui n'accuse jamais un vivant : un fichier qui atteint `M`
 * et porte le mot `X` pour une autre raison (un homonyme local) le fait vivre. Le
 * contrôle peut manquer un mort ; il ne crie pas sur du légitime (leçon de C16).
 */
import { posix } from 'node:path';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { modulesImportes } from './lib-catalogue.mjs';

const DECLARATION =
	/^export (?:declare )?(?:async )?(?:const|let|function\*?|class|enum|interface|type|abstract class) ([\w$]+)/gm;

/**  Une instruction de réexport : `export * from '…'`, `export { … } from '…'`,
 *   `export type { … } from '…'` — et `export { a, b };` sans source. */
const REEXPORT =
	/^export\s+(?:type\s+)?(?:\*(?:\s+as\s+[\w$]+)?|\{[^}]*\})(?:\s+from\s+['"]([^'"]+)['"])?\s*;?/gm;

/** Les noms exportés par déclaration dans un source TypeScript. PURE. */
export function exportsDeclares(source) {
	return [...neutraliserCommentaires(source).matchAll(DECLARATION)].map((m) => m[1]);
}

/** Les mots entiers d'un texte, comptés. PURE. */
export function compterMots(texte, compteur = new Map()) {
	for (const [mot] of texte.matchAll(/[\w$]+/g)) compteur.set(mot, (compteur.get(mot) ?? 0) + 1);
	return compteur;
}

/** Les modules qu'un source RÉEXPORTE (`export … from '…'`), tels qu'écrits. PURE. */
export function modulesReexportes(source) {
	return [...neutraliserCommentaires(source).matchAll(REEXPORT)].map((m) => m[1]).filter(Boolean);
}

/**
 * Les noms qu'un source réexporte NOMMÉMENT (`export { a, type B, c as d } from '…'`) :
 * le nom sous lequel il se réexporte. Un `export *` ne nomme rien. PURE.
 */
export function nomsReexportes(source) {
	return [...neutraliserCommentaires(source).matchAll(REEXPORT)]
		.filter((m) => m[1] && m[0].includes('{'))
		.flatMap((m) => m[0].slice(m[0].indexOf('{') + 1, m[0].indexOf('}')).split(','))
		.map((n) =>
			n
				.replace(/^\s*type\s+/, '')
				.split(/\s+as\s+/)
				.pop()
				.trim(),
		)
		.filter(Boolean);
}

/** Le source, commentaires et instructions de réexport blanchis. PURE. */
export function sansReexports(source) {
	return neutraliserCommentaires(source).replace(REEXPORT, '');
}

/**
 * Le chemin d'un module importé, ou `null` hors du front. Formes lues : `#lib/…`,
 * `/src/…` (la racine Vite d'un e2e), relative. La seule écriture de cette résolution
 * dans les scripts : `check-catalogue` et `lib-props-passees` l'empruntent (#3457).
 * PURE.
 *
 * @param existe `(chemin) => boolean`
 * @param racine ce qui précède `lib/` : `'src/'` (chemins relatifs au front, défaut) ou
 *   `''` (chemins relatifs à `src/`)
 * @param suffixes les terminaisons essayées, dans l'ordre
 */
export function resoudreModule(
	depuis,
	module,
	existe,
	{ racine = 'src/', suffixes = ['', '.ts', '/index.ts'] } = {},
) {
	let base;
	if (module.startsWith('#lib/')) base = `${racine}lib/${module.slice(5)}`;
	else if (module.startsWith('/src/')) base = racine + module.slice(5);
	else if (module.startsWith('.')) base = posix.join(posix.dirname(depuis), module);
	else return null;
	return suffixes.map((s) => base + s).find(existe) ?? null;
}

/**
 * Les exports de `lib` qui n'ont aucun appelant de production. PURE.
 *
 * Un nom réexporté nommément par un baril (`export { x } from`) y est jugé comme un
 * export du baril : un chemin d'import que plus personne n'emprunte est un alias mort
 * (`standards/02` §1.6) — c'étaient cinq des dix réexports de `utils.ts` (#3457).
 *
 * @param {Record<string, string>} lib         chemin → source des modules `.ts` de `#lib`
 * @param {Record<string, string>} production  chemin → source de tout `src/` (lib compris)
 * @param {Record<string, string>} controles   chemin → texte des e2e, scripts, tests de l'API
 * @returns {{ total: number, sansAppelant: { chemin: string, nom: string, reexport: boolean, citePar: string[] }[] }}
 */
export function exportsSansAppelant(lib, production, controles) {
	const existe = (c) => c in lib;
	const declares = Object.fromEntries(
		Object.entries(lib).map(([c, s]) => [c, [...new Set(exportsDeclares(s))]]),
	);
	const reexportes = Object.fromEntries(
		Object.entries(lib).map(([c, s]) => [c, [...new Set(nomsReexportes(s))]]),
	);
	const juges = (m) => [...declares[m], ...reexportes[m]];
	const barils = Object.fromEntries(
		Object.entries(lib).map(([c, s]) => [
			c,
			modulesReexportes(s)
				.map((m) => resoudreModule(c, m, existe))
				.filter(Boolean),
		]),
	);
	/** Les modules de `lib` qu'un fichier atteint : ses imports, puis les barils traversés. */
	const atteints = (chemin, source) => {
		const vus = new Set();
		const pile = modulesImportes(source)
			.map((m) => resoudreModule(chemin, m, existe))
			.filter(Boolean);
		while (pile.length) {
			const m = pile.pop();
			if (vus.has(m)) continue;
			vus.add(m);
			pile.push(...barils[m]);
		}
		vus.delete(chemin);
		return vus;
	};
	const vivants = new Set();
	for (const [chemin, source] of Object.entries(production)) {
		const modules = atteints(chemin, source);
		if (!modules.size) continue;
		const mots = compterMots(sansReexports(source));
		for (const m of modules)
			for (const nom of juges(m)) if (mots.has(nom)) vivants.add(`${m}#${nom}`);
	}
	//  L'usage interne : plus d'occurrences que de déclarations.
	for (const [chemin, source] of Object.entries(lib)) {
		const mots = compterMots(sansReexports(source));
		const decl = compterMots(exportsDeclares(source).join(' '));
		for (const nom of juges(chemin))
			if ((mots.get(nom) ?? 0) > (decl.get(nom) ?? 0)) vivants.add(`${chemin}#${nom}`);
	}
	const motsControles = Object.entries(controles).map(([c, s]) => [c, compterMots(s)]);
	const sansAppelant = [];
	let total = 0;
	for (const chemin of Object.keys(lib)) {
		total += declares[chemin].length;
		for (const nom of juges(chemin)) {
			if (vivants.has(`${chemin}#${nom}`)) continue;
			const citePar = motsControles.filter(([, mots]) => mots.has(nom)).map(([c]) => c);
			sansAppelant.push({ chemin, nom, reexport: !declares[chemin].includes(nom), citePar });
		}
	}
	return { total, sansAppelant };
}

/**
 * Les déclarations de `LUS_PAR_UN_CONTROLE` qui ne servent plus, avec leur raison. PURE.
 *
 * Une entrée tient tant que l'export existe, n'a toujours aucun appelant de production,
 * et que le contrôle qu'elle nomme le cite encore.
 */
export function declarationsPerimees(declarations, sansAppelant, existants) {
	const parCle = new Map(sansAppelant.map((e) => [`${e.chemin}#${e.nom}`, e]));
	const fautes = [];
	for (const [cle, { controle }] of Object.entries(declarations)) {
		if (!existants.has(cle)) fautes.push(`${cle} : l’export n’existe plus`);
		else if (!parCle.has(cle)) fautes.push(`${cle} : il a un appelant de production`);
		else if (!parCle.get(cle).citePar.includes(controle))
			fautes.push(`${cle} : ${controle} ne le cite plus`);
	}
	return fautes;
}

/**
 * Les fautes de la liste `DETTE` : une entrée résolue (l'export a disparu ou gagné un
 * appelant) qu'on n'a pas retirée, ou un plafond qui ne suit pas la liste — il ne
 * remonte jamais, et descend avec elle. PURE.
 */
export function fautesDeLaDette(dette, plafond, sansAppelant) {
	const restants = new Set(sansAppelant.map((e) => `${e.chemin}#${e.nom}`));
	const fautes = Object.keys(dette)
		.filter((cle) => !restants.has(cle))
		.map(
			(cle) =>
				`DETTE ${cle} : résolue (retiré ou appelé) — retirer l’entrée, abaisser PLAFOND_DETTE`,
		);
	const taille = Object.keys(dette).length;
	if (taille !== plafond)
		fautes.push(
			`DETTE compte ${taille} entrée(s) pour un plafond de ${plafond} : ` +
				'le plafond suit la liste, et ne remonte jamais',
		);
	return fautes;
}
