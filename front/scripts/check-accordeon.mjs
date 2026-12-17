/**
 * Auto-test de `#lib/accordeon.ts` — un seul bloc déplié à la fois (30/09/2026).
 *
 * Demandé : « déplier une section replie les autres, sans exception ». Le module
 * porte les trois formes de la règle ; ce test éprouve les deux qui se testent
 * sans navigateur — l'état pur et les groupes —, et surtout les deux EXCEPTIONS
 * arbitrées, qu'une réécriture pressée effacerait :
 *   - une carte en correction reste ouverte quand une autre liste prend la main ;
 *   - un membre détruit rend la main (sinon un bloc ouvert sur une page quittée
 *     replierait, à la page suivante, le premier bloc qui s'ouvre).
 * La troisième forme — les `<details>` natifs — l'est par `e2e/accordeon.spec.ts`.
 *
 * Il REFUSE aussi un nouvel état d'ouverture tenu par un `Set` : c'est la forme
 * qui laisse plusieurs blocs ouverts, et c'est par elle que la règle fuyait
 * (archives par année, kanban, diagnostics — corrigés le 30/09/2026).
 *
 * Usage : npm run lint:accordeon   (`--selftest` : l'épreuve du module et du relevé, #3452)
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

// ── Aucun nouvel état d'ouverture en `Set` ─────────────────────────────────
//
//  Les deux existants sont des accordéons — le `Set` y est toujours remis à UN
//  élément —, mais sous une forme qui permettrait d'en mettre deux : déclarés
//  ici, ils ne se multiplient plus. La liste ne fait que baisser ; une entrée qui
//  ne sert plus fait échouer le contrôle. Vide depuis le 30/10/2026 (#2317) : les
//  deux dernières (`ListeTickets`, `OngletDescriptifPages`) tiennent un identifiant.
const EXCEPTIONS = new Set([]);
const RE_SET_OUVERTURE =
	/(?:let|const)\s+(\w*(?:ouvert|Ouvert|deplie|Deplie|depli|Depli|expanded|Expanded)\w*)\s*(?::[^=;]+)?=\s*new Set(?![A-Za-z])/g;
/** Les états d'ouverture en `Set` d'un source : leurs noms. PURE (#3452). */
function setsOuverture(source) {
	return [...source.matchAll(RE_SET_OUVERTURE)].map((m) => m[1]);
}

if (process.argv.includes('--selftest')) {
	const { autotestAccordeon } = await import('./check-accordeon.selftest.mjs');
	await autotestAccordeon(setsOuverture);
}

const echecs = [];
const racine = new URL('../src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
function fichiers(dir) {
	return readdirSync(dir).flatMap((n) => {
		const p = join(dir, n);
		if (statSync(p).isDirectory()) return fichiers(p);
		return /\.(svelte|ts)$/.test(n) ? [p] : [];
	});
}
const vus = new Set();
const lus = fichiers(racine);
for (const f of lus) {
	const rel = relative(racine, f).split(sep).join('/');
	for (const nom of setsOuverture(readFileSync(f, 'utf-8'))) {
		const cle = `${rel}:${nom}`;
		if (EXCEPTIONS.has(cle)) vus.add(cle);
		else
			echecs.push(
				`${cle} : un état d'ouverture en \`Set\` laisse plusieurs blocs ouverts — un identifiant et \`basculer\` (\`#lib/accordeon\`).`,
			);
	}
}
for (const e of EXCEPTIONS)
	if (!vus.has(e)) echecs.push(`${e} : exception déclarée qui ne sert plus — la retirer.`);

//  Le relevé légitime est VIDE : il ne distingue « aucun `Set` » de « rien lu » que par
//  le compte des fichiers — le motif, lui, s'éprouve sous `--selftest` (`standards/04` §27).
if (lus.length === 0) {
	console.error('✗ accordeon — aucun fichier lu sous `src/` : INCONNU, pas OK.');
	process.exit(2);
}
if (echecs.length) {
	console.error(`✗ accordeon — ${echecs.length} écart(s) :\n`);
	for (const e of echecs) console.error('  ' + e);
	process.exit(1);
}
console.log(
	`✓ accordeon : ${lus.length} fichiers lus, aucun état d’ouverture en \`Set\` ` +
		`(${EXCEPTIONS.size} exception(s) déclarée(s)).`,
);
