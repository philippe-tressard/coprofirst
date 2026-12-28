/**
 * Garde-fou — **tout `<iframe>` porte un bac à sable VIDE** (#2945).
 *
 * Un aperçu fidèle (courriel, affiche) s'affiche par `<iframe srcdoc>` SANS être
 * assaini : c'est tenable parce qu'un cadre sans `allow-scripts` ni
 * `allow-same-origin` n'exécute rien et ne lit rien de l'application. `sandbox` nu ou
 * `sandbox=""` passe ; une valeur, une expression ou l'absence d'attribut est refusée.
 *
 * Seconde moitié de `npm run lint:html` : du HTML non assaini entre par `{@html}` ou par
 * un cadre, et les deux portes se jugent ensemble. Cette règle vivait dans
 * `check-ilots-clairs.mjs` (retiré le 28/12/2026) ; la classe `ilot-clair`, purement
 * visuelle, reste mesurée par `e2e/sombre-zone-d.spec.ts`.
 *
 * Usage : npm run lint:html
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { autotest, inconnu } from './lib-autotest.mjs';
import { balisesOuvrantes, ligneDe } from './lib-balises.mjs';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { fichiersSources } from './lib-source-unique.mjs';

const SRC = fileURLToPath(new URL('../src', import.meta.url));

/** Les `<iframe>` d'une source et ceux sans bac à sable vide : `{ cadres, fautes: [ligne] }`. PURE. */
function releve(source) {
	const cadres = balisesOuvrantes(neutraliserCommentaires(source), '[iI][fF][rR][aA][mM][eE]');
	const fautes = cadres
		.filter((c) => !/\ssandbox(?:\s*=\s*(["'])\s*\1)?(?=[\s/>])/.test(c.balise))
		.map((c) => ligneDe(source, c.index));
	return { cadres: cadres.length, fautes };
}

if (process.argv.includes('--selftest')) {
	const { cas, fin } = autotest('lint:html (bac à sable)', (s) => releve(s).fautes);
	cas(
		'vide, nu ou à guillemets simples : passe',
		[],
		'<iframe sandbox="" srcdoc={x}></iframe><iframe sandbox title="t"></iframe><iframe sandbox=\'\'></iframe>',
	);
	cas('absent : refusé, ligne donnée', [2], '<div>\n<iframe srcdoc={x}></iframe></div>');
	cas('ouvert par un jeton : refusé', [1], '<iframe sandbox="allow-scripts" srcdoc={x}></iframe>');
	cas('calculé : refusé', [1], '<iframe sandbox={s}></iframe>');
	cas('`data-sandbox` n’est pas `sandbox`', [1], '<iframe data-sandbox="" srcdoc={x}></iframe>');
	cas(
		'une flèche dans un attribut ne coupe pas la balise',
		[],
		'<iframe on:load={() => a > b} sandbox=""></iframe>',
	);
	cas('la casse ne cache pas un cadre', [1], '<IFRAME srcdoc={x}></IFRAME>');
	cas('un cadre en commentaire ne compte pas', [], '<!-- <iframe></iframe> -->');
	fin();
}

let cadres = 0;
const fautes = [];
for (const chemin of fichiersSources(SRC, ['.svelte'])) {
	const r = releve(readFileSync(chemin, 'utf8'));
	cadres += r.cadres;
	for (const n of r.fautes) fautes.push(`${chemin.slice(chemin.indexOf('/src/') + 1)}:${n}`);
}
//  Cas zéro : sans aucun cadre lu, la règle ne mesure rien.
if (cadres === 0)
	inconnu('aucun `<iframe>` lu dans src/', 'Le lecteur est cassé, ou la règle n’a plus d’objet.');
if (fautes.length) {
	console.error('\n✗ `<iframe>` sans bac à sable vide — il peut exécuter du HTML non assaini :\n');
	for (const f of fautes) console.error(`  ${f}`);
	console.error(
		'\n  Écrire `sandbox=""`, sans aucun jeton d’ouverture (`security-audit` §2, #2945).\n',
	);
	process.exit(1);
}
console.log(`✓ Bac à sable : ${cadres} cadre(s), tous à \`sandbox\` vide`);
