/**
 * **Une traduction anglaise ne sert pas deux notions** (#3358, 11/12/2026).
 *
 * « Site manager » traduisait à la fois « Gestionnaire du site » et « Chef de chantier » —
 * son sens premier en anglais britannique : le lecteur anglais ne distinguait plus deux
 * personnes que le français distingue. Ce module relève les HOMONYMES : un même texte
 * anglais qui traduit deux sources françaises distinctes, dans le catalogue du site et
 * dans celui de l'API (`messages_api.json`) réunis — les apps recopient les deux.
 *
 * Ne comptent pas : une source restée identique (texte non traduit), et les variantes
 * d'ACCORD d'un même mot (« Annulé », « Annulée » → « Cancelled ») — l'anglais n'accorde
 * pas, ce n'est pas deux notions. Le reste se déclare dans `HOMONYMES_ADMIS`
 * (`catalogue-homonymes-admis.mjs`), qui ne fait que baisser. PUR.
 */

/** Sans accents, sans ponctuation, en minuscules. */
const normaliser = (s) =>
	s
		.normalize('NFD')
		.replace(/\p{M}/gu, '')
		.replace(/[^\p{L}\p{N}]+/gu, ' ')
		.trim()
		.toLowerCase();

/** Les articles et pronoms qui s'accordent (« ne le lit », « ne la lit »). */
const ARTICLES = new Set(['le', 'la', 'les']);

/** La racine d'accord : chaque mot sans sa marque de genre ou de nombre. */
const racine = (s) =>
	normaliser(s)
		.split(' ')
		.map((m) => (ARTICLES.has(m) ? 'le' : m.replace(/[es]+$/, '')))
		.join(' ');

/** Les paires (français, anglais) du catalogue de l'API : tables de textes ou {fr, en}. */
export function pairesDeLApi(messages) {
	const paires = [];
	for (const section of Object.values(messages))
		if (section && typeof section === 'object')
			for (const [cle, v] of Object.entries(section))
				paires.push(typeof v === 'string' ? [cle, v] : [v?.fr, v?.en]);
	return paires.filter(([fr, en]) => typeof fr === 'string' && typeof en === 'string');
}

/** Les homonymes : texte anglais → sources françaises de notions distinctes, triées. */
export function homonymes(paires) {
	const par = new Map();
	for (const [fr, en] of paires) {
		if (!fr || !en || fr === en) continue;
		par.set(en, (par.get(en) ?? new Set()).add(fr));
	}
	const sortie = new Map();
	for (const [en, sources] of par)
		if (new Set([...sources].map(racine)).size > 1) sortie.set(en, [...sources].sort());
	return sortie;
}

/** Les fautes : un homonyme non déclaré, et une déclaration qui ne sert plus. */
export function fautesHomonymes(paires, admis) {
	const trouves = homonymes(paires);
	const fautes = [];
	for (const [en, sources] of trouves)
		if (!(en in admis))
			fautes.push(
				`homonyme : « ${en} » traduit ${sources.map((s) => `« ${s} »`).join(', ')} — ` +
					'un mot par notion, ou le déclarer dans HOMONYMES_ADMIS avec sa raison',
			);
	for (const en of Object.keys(admis))
		if (!trouves.has(en))
			fautes.push(`HOMONYMES_ADMIS : « ${en} » n'est plus un homonyme — retirer l'entrée`);
	return fautes;
}
