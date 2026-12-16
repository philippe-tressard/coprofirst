#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Garde-fou — **une fonction courte ne s'écrit pas deux fois dans `front/src`.**
 *
 * ## L'angle mort qu'il bouche (#3588)
 *
 * Le plafond de clones de `front/src` (jscpd, `scripts/ci/clones_python.py`, #3462)
 * compte des suites d'au moins 50 jetons. Une fonction courte au corps identique passe
 * dessous : `remplacerParId` était écrite dix fois, `basculerDans` six, `clicHors` et
 * `plusRecenteDabord` deux, sans qu'aucun contrôle le voie (audit du 13/12/2026, relevé
 * des corps identiques de `standards/02` §1 ter).
 *
 * ## Ce qu'il mesure
 *
 * Chaque fonction des `.ts`, `.js` et des blocs `<script>` des `.svelte` (déclaration,
 * expression, fléchée, méthode) est réduite à son arbre syntaxique : les commentaires
 * tombent, et chaque nom de variable est remplacé par son rang d'apparition — deux
 * copies ne diffèrent que par les noms qu'elles capturent (`maj`, `updated`, `reglee`).
 * Les noms de propriété, de la fonction appelée, les clés d'un objet abrégé et les
 * littéraux (chaînes, gabarits, nombres, motifs) restent tels quels : `supprimer(id)` et
 * `archiver(id)`, ou deux appels à deux routes, ne sont pas une copie.
 * Les fonctions d'au moins `SEUIL` nœuds sont groupées par empreinte. Un groupe dont
 * chaque membre est contenu dans un membre d'un autre groupe n'est pas compté : deux
 * jumelles qui contiennent la même fléchée font une copie, pas deux.
 *
 * `SEUIL` est le plus haut qui attrape les quatre formes nommées par l'audit, dans leur
 * écriture d'avant #3462 (les cas de l'autotest) : `remplacerParId` fait 16 nœuds.
 *
 * ## Ce qu'il ne mesure pas
 *
 * Les expressions du gabarit d'un composant (`on:click={…}` hors `<script>`) et les
 * fonctions de moins de `SEUIL` nœuds. Ce que jscpd voit déjà n'est pas recompté à part.
 *
 * ## La règle
 *
 * Le nombre de groupes est au PLAFOND, qui échoue dans les deux sens, comme celui des
 * clones (#1564) : la marge libérée par une factorisation ne sert pas à en écrire une
 * autre. Un groupe légitime se déclare dans `EXCEPTIONS`, par son empreinte et sa
 * raison ; une exception qui ne sert plus fait échouer.
 *
 * Lancer : node scripts/check-fonctions-jumelles.mjs [--selftest] [--detail]
 */
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
import { autotest } from './lib-autotest.mjs';
import { blocsScript } from './lib-blocs-script.mjs';
import { fichiersSources, plancherAtteint } from './lib-source-unique.mjs';

const RACINE = 'src';
const EXTENSIONS = ['.ts', '.js', '.svelte'];

/** Le plus petit corps compté (en nœuds de l'arbre) : la taille de `remplacerParId`. */
const SEUIL = 16;

/** Le nombre de groupes de jumelles, mesuré le 16/12/2026 (#3588) — il ne fait que baisser. */
const PLAFOND = 18;

/** Cas zéro : `front/src` portait 3 180 fonctions le 16/12/2026. */
const PLANCHER_FONCTIONS = 2000;

/** Les groupes légitimes, par empreinte (`--detail` l'imprime) : `{ empreinte: raison }`. */
const EXCEPTIONS = {};

const estFonction = (n) =>
	ts.isFunctionDeclaration(n) ||
	ts.isFunctionExpression(n) ||
	ts.isArrowFunction(n) ||
	ts.isMethodDeclaration(n);

const estLitteral = (n) =>
	ts.isStringLiteral(n) ||
	ts.isNumericLiteral(n) ||
	ts.isNoSubstitutionTemplateLiteral(n) ||
	ts.isTemplateHead(n) ||
	ts.isTemplateMiddle(n) ||
	ts.isTemplateTail(n) ||
	ts.isRegularExpressionLiteral(n);

/** Vrai si l'identifiant `n` nomme une propriété, pas une variable. */
function nommePropriete(n) {
	const p = n.parent;
	if (!p) return false;
	if (ts.isPropertyAccessExpression(p) || ts.isQualifiedName(p))
		return p.name === n || p.right === n;
	if (ts.isPropertyAssignment(p) || ts.isMethodDeclaration(p) || ts.isPropertySignature(p))
		return p.name === n;
	//  `{ a: x }` en déstructuration : `a` est la clé, `x` la variable.
	if (ts.isBindingElement(p)) return p.propertyName === n;
	return false;
}

/** Vrai si l'identifiant `n` est la fonction appelée (`f(…)`, `new F(…)`) : son nom reste. */
const estAppele = (n) =>
	(ts.isCallExpression(n.parent) || ts.isNewExpression(n.parent)) && n.parent.expression === n;

/** L'empreinte d'une fonction et sa taille. PURE. */
function empreinte(fn) {
	const rangs = new Map();
	const rang = (nom) => {
		if (!rangs.has(nom)) rangs.set(nom, `$${rangs.size}`);
		return rangs.get(nom);
	};
	const parts = [];
	let noeuds = 0;
	const visiter = (n) => {
		noeuds++;
		if (ts.isShorthandPropertyAssignment(n)) {
			//  `{ k }` : la clé reste, la valeur lue est une variable.
			parts.push(`{${n.name.text}:${rang(n.name.text)}}`);
			return;
		}
		if (ts.isIdentifier(n))
			parts.push(nommePropriete(n) || estAppele(n) ? `.${n.text}` : rang(n.text));
		else if (estLitteral(n)) parts.push(`${ts.SyntaxKind[n.kind]}:${JSON.stringify(n.text)}`);
		else parts.push(ts.SyntaxKind[n.kind]);
		parts.push('(');
		ts.forEachChild(n, visiter);
		parts.push(')');
	};
	for (const p of fn.parameters) visiter(p);
	parts.push('=>');
	visiter(fn.body);
	return { cle: parts.join(' '), noeuds };
}

/**
 * Les fonctions d'au moins `seuil` nœuds de `sources` (`{ chemin: texte }`) :
 * `[{ cle, chemin, ligne, debut, fin }]`, et le nombre de fonctions lues. PURE.
 */
export function fonctions(sources, seuil = SEUIL) {
	const sortie = [];
	let lues = 0;
	for (const [chemin, texte] of Object.entries(sources)) {
		const blocs = chemin.endsWith('.svelte') ? blocsScript(texte) : [{ code: texte, debut: 0 }];
		for (const { code, debut } of blocs) {
			const decalage = texte.slice(0, debut).split('\n').length - 1;
			const sf = ts.createSourceFile(chemin, code, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
			const parcourir = (n) => {
				if (estFonction(n) && n.body) {
					lues++;
					const { cle, noeuds } = empreinte(n);
					if (noeuds >= seuil) {
						const ligne = sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1 + decalage;
						sortie.push({ cle, chemin, ligne, debut: debut + n.getStart(sf), fin: debut + n.end });
					}
				}
				ts.forEachChild(n, parcourir);
			};
			parcourir(sf);
		}
	}
	return { fonctions: sortie, lues };
}

const empreinteCourte = (cle) => createHash('sha256').update(cle).digest('hex').slice(0, 12);

/** Les groupes de jumelles : `[{ empreinte, membres }]`, imbriqués retirés. PURE. */
export function groupes(liste) {
	const parCle = new Map();
	for (const f of liste) {
		if (!parCle.has(f.cle)) parCle.set(f.cle, []);
		parCle.get(f.cle).push(f);
	}
	const multiples = [...parCle.entries()].filter(([, m]) => m.length > 1);
	const contenu = (a, b) =>
		a !== b && a.chemin === b.chemin && b.debut <= a.debut && a.fin <= b.fin;
	const autres = (cle) => multiples.filter(([c]) => c !== cle).flatMap(([, m]) => m);
	return multiples
		.filter(([cle, membres]) => !membres.every((a) => autres(cle).some((b) => contenu(a, b))))
		.map(([cle, membres]) => ({ empreinte: empreinteCourte(cle), membres }));
}

/** Le verdict : groupes hors exceptions, exceptions qui ne servent plus. PURE. */
export function verdict(trouves, exceptions = EXCEPTIONS) {
	const servies = new Set(trouves.map((g) => g.empreinte));
	return {
		comptes: trouves.filter((g) => !(g.empreinte in exceptions)),
		mortes: Object.keys(exceptions).filter((e) => !servies.has(e)),
	};
}

const nbGroupes = (sources) => groupes(fonctions(sources).fonctions).length;

if (process.argv.includes('--selftest')) {
	const { cas, verifier, fin } = autotest('lint:fonctions-jumelles', nbGroupes);
	//  Les quatre formes de l'audit, dans leur écriture d'avant #3462 : chacune est refusée.
	cas('remplacerParId : deux noms capturés différents', 1, {
		'a.svelte': '<script>annonces = annonces.map((a) => (a.id === maj.id ? maj : a));</script>',
		'b.svelte': '<script>baux = baux.map((b) => (b.id === updated.id ? updated : b));</script>',
	});
	cas('basculerDans : la case cochée ou décochée', 1, {
		'a.svelte':
			'<script>function toggleLot(id) {\n\tif (lotIds.has(id)) lotIds.delete(id);\n\telse lotIds.add(id);\n\tlotIds = new Set(lotIds);\n}</script>',
		'b.svelte':
			'<script>function choisir(n) {\n\tif (choix.has(n)) choix.delete(n);\n\telse choix.add(n);\n\tchoix = new Set(choix);\n}</script>',
	});
	cas('clicHors : le clic hors de la bulle', 1, {
		'a.svelte':
			'<script>function clicDehors(e) {\n\tconst chemin = e.composedPath();\n\tif (bulle && !chemin.includes(zone) && !chemin.includes(bouton)) fermer();\n}</script>',
		'b.svelte':
			'<script>function surClic(e) {\n\tconst chemin = e.composedPath();\n\tif (position && !chemin.includes(zone) && !chemin.includes(bouton)) fermer();\n}</script>',
	});
	cas('plusRecenteDabord : la plus récente d’abord', 1, {
		'a.ts':
			'x.sort((a, b) => new Date(b.mis_a_jour_le ?? b.cree_le).getTime() - new Date(a.mis_a_jour_le ?? a.cree_le).getTime());',
		'b.ts':
			'y.sort((p, q) => new Date(q.mis_a_jour_le ?? q.cree_le).getTime() - new Date(p.mis_a_jour_le ?? p.cree_le).getTime());',
	});
	//  Ce qui n'est pas une copie.
	cas('deux routes différentes', 0, {
		'a.ts': 'export const f = (id: number) => api.delete<void>(`/annonces/${id}/photos`);',
		'b.ts': 'export const g = (id: number) => api.delete<void>(`/idees/${id}/photos`);',
	});
	cas('un objet abrégé garde ses clés', 0, {
		'a.ts': 'const f = ([k, v]) => ({ k, v, total: k + v * 2, n: 1 });',
		'b.ts': 'const g = ([a, b]) => ({ a, b, total: a + b * 2, n: 1 });',
	});
	cas('deux fonctions appelées différentes', 0, {
		'a.ts': 'const f = async (id: number) => { await supprimer(id, true); recharger(); };',
		'b.ts': 'const g = async (id: number) => { await archiver(id, true); recharger(); };',
	});
	cas('deux propriétés différentes', 0, {
		'a.ts': 'liste.map((x) => (x.id === maj.id ? maj : x));',
		'b.ts': 'liste.map((x) => (x.code === maj.code ? maj : x));',
	});
	cas('sous le seuil', 0, {
		'a.ts': 'l.find((x) => x.id === y);',
		'b.ts': 'm.find((z) => z.id === w);',
	});
	cas('les commentaires ne comptent pas', 1, {
		'a.ts': 'l.map((a) => (a.id === m.id ? m : a)); // remplace',
		'b.ts': 'k.map((b) => /* la correction */ (b.id === n.id ? n : b));',
	});
	cas('deux jumelles qui contiennent la même fléchée font un groupe', 1, {
		'a.ts':
			'function f(l, m) {\n\tconst r = l.map((a) => (a.id === m.id ? m : a));\n\treturn r.length + 1;\n}',
		'b.ts':
			'function g(k, n) {\n\tconst s = k.map((b) => (b.id === n.id ? n : b));\n\treturn s.length + 1;\n}',
	});
	cas('deux copies dans un même fichier', 1, {
		'a.svelte':
			'<script>\nx = x.map((a) => (a.id === m.id ? m : a));\ny = y.map((b) => (b.id === n.id ? n : b));\n</script>',
	});
	const deux = groupes(
		fonctions({
			'a.ts': 'l.map((a) => (a.id === m.id ? m : a));',
			'b.ts': 'k.map((b) => (b.id === n.id ? n : b));',
		}).fonctions,
	);
	const cle = deux[0].empreinte;
	verifier(
		'une exception déclarée sort le groupe du compte',
		0,
		verdict(deux, { [cle]: 'raison' }).comptes.length,
	);
	verifier(
		'une exception qui ne sert plus est nommée',
		['000000000000'],
		verdict(deux, { '000000000000': 'raison' }).mortes,
	);
	verifier(
		'la ligne d’un bloc <script> est celle du fichier',
		3,
		fonctions({
			'a.svelte': '<p>\n</p>\n<script>const f = (a) => (a.id === m.id ? m : a);</script>',
		}).fonctions[0].ligne,
	);
	fin();
}

const sources = Object.fromEntries(
	fichiersSources(RACINE, EXTENSIONS)
		.filter((f) => !f.endsWith('.d.ts'))
		.map((f) => [f, readFileSync(f, 'utf8')]),
);
const { fonctions: mesurees, lues } = fonctions(sources);
if (!plancherAtteint('Fonctions jumelles', lues, PLANCHER_FONCTIONS)) process.exit(1);

const trouves = groupes(mesurees);
const { comptes, mortes } = verdict(trouves);
const detail = (g) =>
	`  ${g.empreinte}  ${g.membres.map((m) => `${m.chemin}:${m.ligne}`).join('  ')}`;
if (process.argv.includes('--detail')) for (const g of trouves) console.log(detail(g));

let ko = false;
if (mortes.length) {
	console.error(
		`✗ Exception(s) qui ne servent plus — les retirer d'EXCEPTIONS : ${mortes.join(', ')}`,
	);
	ko = true;
}
if (comptes.length > PLAFOND) {
	console.error(
		`✗ ${comptes.length} groupes de fonctions jumelles pour un plafond de ${PLAFOND} (seuil ${SEUIL} nœuds) :`,
	);
	for (const g of comptes) console.error(detail(g));
	console.error(
		'  Une fonction écrite deux fois s’écrit une fois dans `#lib` et s’importe (standards/02) ;\n' +
			'  un groupe légitime se déclare dans EXCEPTIONS avec sa raison.',
	);
	ko = true;
} else if (comptes.length < PLAFOND) {
	console.error(
		`✗ ${comptes.length} groupes pour un plafond de ${PLAFOND} : baisser PLAFOND à ${comptes.length} ` +
			'dans `scripts/check-fonctions-jumelles.mjs` — la marge libérée servirait à en écrire un autre.',
	);
	ko = true;
}
if (ko) process.exit(1);
console.log(
	`✓ Fonctions jumelles : ${comptes.length} groupe(s), au plafond (${lues} fonctions lues, seuil ${SEUIL} nœuds).`,
);
