/**
 * Les blocs `<script>` d'un composant — lus UNE fois (#3573).
 *
 * Quatre contrôles écrivaient chacun leur motif : `check-gardes-auth`,
 * `check-types-locaux`, `check-vocabulaire-recopie` et `check-imports-rattrapes`.
 * Les deux premiers manquaient une balise en capitales et une fermeture
 * `</script >` : CodeQL l'a levé en alerte haute (js/bad-tag-filter) sur la PR
 * `dev → main` du train 5, quand #3451 a touché la ligne de `check-gardes-auth`.
 *
 * ⚠️ C'est une LECTURE de source, pas un assainissement : un appelant qui veut
 * retirer les scripts d'un texte les blanchit par positions (`debut`, `code`),
 * jamais par `.replace` sur ce motif.
 *
 * Usage : `blocsScript(source)` → `[{ code, debut }]`, `debut` étant la
 * position du code dans le fichier, après la balise ouvrante.
 * Autotest : node scripts/lib-blocs-script.mjs --selftest
 */
import { autotest } from './lib-autotest.mjs';

/** `i` : `<SCRIPT>` ; `\b[^>]*` à la fermeture : `</script >` (CodeQL js/bad-tag-filter). */
export const BLOC_SCRIPT = /(<script\b[^>]*>)([\s\S]*?)<\/script\b[^>]*>/gi;

/** Le pendant pour `<style>` (#3575) : mêmes capitales, même fermeture à blanc. */
export const BLOC_STYLE = /(<style\b[^>]*>)([\s\S]*?)<\/style\b[^>]*>/gi;

/** Un commentaire HTML : `--!>` le ferme aussi (CodeQL js/bad-tag-filter, #3575). */
export const COMMENTAIRE_HTML = /<!--[\s\S]*?--!?>/g;

/**
 * `source` où chaque bloc des `motifs` est BLANCHI — ses caractères en espaces, ses
 * sauts de ligne gardés : lignes et colonnes ne bougent pas. Les motifs passent dans
 * l'ordre donné, chacun sur le texte déjà blanchi par les précédents. Par positions,
 * jamais par `.replace` sur un motif de balise (en-tête). PURE.
 */
export function blanchirBlocs(source, motifs) {
	let texte = source;
	for (const motif of motifs) {
		let sortie = '';
		let pos = 0;
		for (const m of texte.matchAll(motif)) {
			sortie += texte.slice(pos, m.index) + m[0].replace(/[^\n]/g, ' ');
			pos = m.index + m[0].length;
		}
		texte = sortie + texte.slice(pos);
	}
	return texte;
}

/** Les blocs `<script>` de `source`, TOUS (#3451) : `[{ code, debut }]`. PURE. */
export function blocsScript(source) {
	return [...source.matchAll(BLOC_SCRIPT)].map((m) => ({
		code: m[2],
		debut: m.index + m[1].length,
	}));
}

if (
	process.argv[1] &&
	import.meta.url.endsWith(process.argv[1].replace(/\\/g, '/').split('/').pop()) &&
	process.argv.includes('--selftest')
) {
	const { cas, verifier, fin } = autotest('lib-blocs-script', blocsScript);
	cas('aucun bloc', [], '<div>rien</div>');
	cas('un bloc, sa position', [{ code: 'a', debut: 8 }], '<script>a</script>');
	cas(
		'deux blocs, module puis instance',
		[
			{ code: 'm', debut: 25 },
			{ code: 'i', debut: 53 },
		],
		'<script context="module">m</script><script lang="ts">i</script>',
	);
	cas('une balise en capitales', [{ code: 'x', debut: 8 }], '<SCRIPT>x</SCRIPT>');
	cas('une fermeture qui porte un blanc', [{ code: 'y', debut: 8 }], '<script>y</script >');
	cas('`<scripts>` n’est pas un bloc', [], '<scripts>z</scripts>');

	//  `blanchirBlocs` (#3575) : capitales, fermetures à blanc, `--!>`, positions gardées.
	const blanchir = (s) => blanchirBlocs(s, [COMMENTAIRE_HTML, BLOC_SCRIPT, BLOC_STYLE]);
	for (const [libelle, attendu, source] of [
		['rien à blanchir', '<p>a</p>', '<p>a</p>'],
		['script en capitales', ' '.repeat(18) + '<p>a</p>', '<SCRIPT>x</SCRIPT><p>a</p>'],
		['style fermé à blanc', '<p>a</p>' + ' '.repeat(17), '<p>a</p><style>b</style >'],
		['lignes gardées', ' '.repeat(8) + '\n' + ' '.repeat(10) + '<p>', '<script>\nx</script><p>'],
		['commentaire fermé par --!>', ' '.repeat(11) + '<p>', '<!-- c --!><p>'],
		['un <script> cité dans un commentaire', ' '.repeat(17) + '<p>', '<!-- <script> --><p>'],
	]) {
		verifier(`blanchir : ${libelle}`, attendu, blanchir(source));
	}
	fin();
}
