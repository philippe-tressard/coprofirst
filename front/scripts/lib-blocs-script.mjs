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
	const { cas, fin } = autotest('lib-blocs-script', blocsScript);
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
	fin();
}
