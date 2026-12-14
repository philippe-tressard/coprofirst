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

/** Les fautes : un compte au-dessus de ce qui est toléré (plafond et non-phrases déclarées),
 *  une tolérance au-dessus du compte, une non-phrase sans raison. PURE. */
export function fautesDesPhrasesCoupees(comptes, plafonds, nonPhrases = {}) {
	const fautes = [];
	const tolere = (f) => (plafonds[f] ?? 0) + (nonPhrases[f]?.n ?? 0);
	for (const [fichier, { raison }] of Object.entries(nonPhrases))
		if (!raison?.trim())
			fautes.push(`catalogue-phrases-coupees.mjs : NON_PHRASES « ${fichier} » sans raison`);
	for (const [fichier, n] of Object.entries(comptes))
		if (n > tolere(fichier))
			fautes.push(
				`${fichier} : ${n} phrase(s) coupée(s) autour d'une balise, ${tolere(fichier)} tolérée(s)` +
					' — une clé par phrase, le mot en valeur par PhraseBalisee (#3422)',
			);
	for (const fichier of new Set([...Object.keys(plafonds), ...Object.keys(nonPhrases)]))
		if ((comptes[fichier] ?? 0) < tolere(fichier))
			fautes.push(
				`catalogue-phrases-coupees.mjs : « ${fichier} » tolère ${tolere(fichier)}, ${comptes[fichier] ?? 0} trouvée(s) — baisser son plafond ou son entrée de NON_PHRASES`,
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
		'une non-phrase déclarée s’ajoute au plafond, sans raison elle échoue',
		[
			fautesDesPhrasesCoupees(
				{ 'a.svelte': 3 },
				{ 'a.svelte': 1 },
				{ 'a.svelte': { n: 2, raison: 'titre' } },
			),
			fautesDesPhrasesCoupees({ 'b.svelte': 1 }, {}, { 'b.svelte': { n: 1, raison: '' } }).length,
		],
		[[], 1],
	);
	verifier(
		'le compte égal au plafond passe',
		fautesDesPhrasesCoupees({ 'a.svelte': 1 }, { 'a.svelte': 1 }),
		[],
	);
}
