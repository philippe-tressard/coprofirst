/**
 * Qui est responsable des données : la politique de confidentialité le dit, elle seule (#3303).
 *
 * Chaque copropriété nomme le sien au point 1 de sa politique — le syndicat représenté par son
 * syndic, ou un copropriétaire. L'inscription l'écrivait en dur (« l'administrateur, CS de la
 * copropriété »), et contredisait la page qu'elle cite.
 *
 * La politique se lit dans la langue où elle est servie : son titre français ou anglais (#4203).
 *
 * Rend le premier paragraphe sous ce titre — le responsable et l'adresse où le joindre —, en
 * TEXTE, ou `null` si la page n'a pas cette rubrique : l'écran y renvoie alors sans affirmer.
 */
export function responsableSelonLaPolitique(html: string): string | null {
	const corps = new DOMParser().parseFromString(html, 'text/html').body;
	const titre = [...corps.querySelectorAll('h2')].find((h) =>
		/responsable du traitement|data controller/i.test(h.textContent ?? ''),
	);
	const suivant = titre?.nextElementSibling;
	if (suivant?.tagName !== 'P') return null;
	return suivant.textContent?.replace(/\s+/g, ' ').trim() || null;
}
