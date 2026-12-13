/**
 * Une phrase COUPÉE autour d'une balise (#3422, suite de #3333) : `{$t('Le fichier')}
 * <strong>…</strong> {$t('sera supprimé')}`. Chaque morceau a l'air d'une phrase entière —
 * `estFragment` ne le voit pas —, mais l'anglais ne peut pas en réordonner les mots. La
 * forme admise est une clé par phrase, le mot en valeur nommé par une variable et rendu par
 * `PhraseBalisee` (`#lib/i18n/phrase`).
 *
 * Mesuré : une jonction `{$t(…)}` immédiatement suivie d'une balise `<strong>`, `<code>`,
 * `<em>` ou `<a>`, ou une telle balise fermée immédiatement suivie de `{$t(`. Le relevé du
 * ticket (130 jonctions) ne comptait que `<strong>` sans parenthèse imbriquée.
 *
 * Plafond par fichier dans `catalogue-phrases-coupees.mjs`, qui ne fait que baisser : un
 * fichier qui dépasse le sien échoue, un plafond plus haut que le compte aussi.
 */

const MOTIF =
	/\{\$t\((?:[^()]|\([^()]*\))*\)\}\s*<(?:strong|code|em|a)[\s>]|<\/(?:strong|code|em|a)>\s*(?=\{\$t\()/g;

/** Le nombre de jonctions coupées d'une source Svelte. PURE. */
export function jonctionsCoupees(source) {
	return (source.match(MOTIF) ?? []).length;
}

/** Les fautes : un compte au-dessus de son plafond, un plafond au-dessus de son compte. PURE. */
export function fautesDesPhrasesCoupees(comptes, plafonds) {
	const fautes = [];
	for (const [fichier, n] of Object.entries(comptes))
		if (n > (plafonds[fichier] ?? 0))
			fautes.push(
				`${fichier} : ${n} phrase(s) coupée(s) autour d'une balise, ${plafonds[fichier] ?? 0} tolérée(s)` +
					' — une clé par phrase, le mot en valeur par PhraseBalisee (#3422)',
			);
	for (const [fichier, plafond] of Object.entries(plafonds))
		if ((comptes[fichier] ?? 0) < plafond)
			fautes.push(
				`catalogue-phrases-coupees.mjs : « ${fichier} » tolère ${plafond}, ${comptes[fichier] ?? 0} trouvée(s) — baisser le plafond`,
			);
	return fautes;
}

/** Les cas du selftest. */
export function casPhrasesCoupees(verifier) {
	verifier(
		'une phrase coupée autour d’un <strong> se compte',
		jonctionsCoupees("{$t('Le fichier')} <strong>{nom}</strong> {$t('sera supprimé')}"),
		2,
	);
	verifier(
		'un appel imbriqué et les balises <code>, <em>, <a> aussi',
		jonctionsCoupees(
			"{$t('Il est {h}', { h: f(x) })}\n<code>x</code>{$t('a')}<em>y</em>\n{$t('b')} <a href=\"/\">z</a>",
		),
		5,
	);
	verifier(
		'PhraseBalisee et un <strong> isolé ne se comptent pas',
		jonctionsCoupees(
			"<PhraseBalisee phrase={$t('Le fichier {nom} sera supprimé')} gras={{ nom }} />\n<strong>{$t('Titre')}</strong>",
		),
		0,
	);
	verifier(
		'un compte au-dessus du plafond, puis un plafond qui ne sert plus',
		fautesDesPhrasesCoupees({ 'a.svelte': 2 }, { 'a.svelte': 1, 'b.svelte': 1 }).length,
		2,
	);
	verifier(
		'le compte égal au plafond passe',
		fautesDesPhrasesCoupees({ 'a.svelte': 1 }, { 'a.svelte': 1 }),
		[],
	);
}
