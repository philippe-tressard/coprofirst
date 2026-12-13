/**
 *  **Une phrase traduite qui porte un mot en gras ou en code** (#3333, point 2).
 *
 *  Écrite en fragments autour d'un `<strong>` — `$t('Saisissez l’')`, `<strong>…</strong>`,
 *  `$t('à la main')` —, une phrase ne se traduit pas : l'anglais ne peut pas réordonner les
 *  mots, et ces clés courtes (« L’ », « ou », « dans le ») sont partagées par tout le site.
 *  Elle s'écrit donc en UNE clé, le mot mis en valeur nommé par une variable :
 *  `$t('Saisissez l’{mot} à la main')`, découpée ici en morceaux que `PhraseBalisee` rend —
 *  texte, ou valeur dans sa balise. Aucun HTML dans le catalogue (il est publié aux apps), et
 *  aucun `{@html}` à l'écran. PUR.
 */

/** Un morceau d'une phrase : du texte, ou la variable `nom` à rendre dans sa balise. */
export type Morceau = { texte: string; nom?: undefined } | { nom: string; texte?: undefined };

/**
 *  Découpe une phrase traduite à ses variables `{nom}` présentes dans `noms` ; toute autre
 *  accolade reste du texte. `decouperPhrase('Saisissez l’{mot} à la main', ['mot'])` →
 *  `[{ texte: 'Saisissez l’' }, { nom: 'mot' }, { texte: ' à la main' }]`.
 */
export function decouperPhrase(phrase: string, noms: readonly string[]): Morceau[] {
	const morceaux: Morceau[] = [];
	let debut = 0;
	for (const m of phrase.matchAll(/\{(\w+)\}/g)) {
		if (!noms.includes(m[1])) continue;
		if (m.index > debut) morceaux.push({ texte: phrase.slice(debut, m.index) });
		morceaux.push({ nom: m[1] });
		debut = m.index + m[0].length;
	}
	if (debut < phrase.length) morceaux.push({ texte: phrase.slice(debut) });
	return morceaux;
}
