/**
 * Les clés calculées du domaine « publications » (#3300) : actualités, annonces, avis,
 * idées, sondages, FAQ, Communauté — lues par `check-catalogue.mjs`, qui en décrit la
 * forme. Chaque source est LUE, jamais recopiée.
 */

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	'{n} vote': 'même mot dans les deux langues',
	'{n} votes': 'même mot dans les deux langues',
	'🛠️ Services': 'même mot dans les deux langues',
};

/** Des libellés d'une entité déclarée (`libelle`, `libelleNouveau`, `libelleModifier`). */
function libellesEntite(lire, chemin, champs = ['libelleNouveau', 'libelleModifier']) {
	const source = lire(chemin);
	return champs.map((champ) => {
		const m = new RegExp(`^\\t${champ}:\\s*(?:'([^']*)'|"([^"]*)")`, 'm').exec(source);
		if (!m) throw new Error(`${chemin} : « ${champ} » introuvable`);
		return m[1] ?? m[2];
	});
}

export function declarations({ lire, valeur }) {
	const libelles = (nom) => () => valeur('src/lib/annonces.ts', nom, true).map((o) => o.label);
	const typesAnnonce = libelles('TYPES_ANNONCE');
	const categoriesAnnonce = libelles('CATEGORIES_ANNONCE');
	const statutsAnnonce = libelles('STATUTS_ANNONCE');
	const statutsIdee = () => valeur('src/lib/idees.ts', 'STATUTS_IDEE', true).map((s) => s.label);
	const entite = (nom, champs) => () => libellesEntite(lire, `src/lib/entites/${nom}.ts`, champs);
	return [
		{
			fichier: 'lib/components/DecorFeteMessage.svelte',
			raison: 'le message d’une fête (`FETES`, #lib/fetes) : un texte, ou une liste datée',
			cles: () =>
				Object.values(valeur('src/lib/fetes.ts', 'FETES', true)).flatMap(({ message }) =>
					typeof message === 'string' ? [message] : message.map(([, texte]) => texte),
				),
		},
		{
			fichier: 'lib/options-publication.ts',
			raison:
				'l’état d’une option active (`OPTIONS_PUBLICATION`) et l’objet que nomme le motif ' +
				'du groupe WhatsApp (`ObjetMotif`)',
			cles: () => [
				...valeur('src/lib/options-publication.ts', 'OPTIONS_PUBLICATION', true).map((o) => o.etat),
				...[
					...(
						/export type ObjetMotif =([^;]+);/.exec(lire('src/lib/options-publication.ts'))?.[1] ??
						''
					).matchAll(/'([^']+)'/g),
				].map((m) => m[1]),
			],
		},
		{
			fichier: 'lib/components/ListeIdees.svelte',
			raison: 'le libellé d’un état d’idée (`STATUTS_IDEE`, #lib/idees)',
			cles: statutsIdee,
		},
		{
			fichier: 'lib/components/OngletIdees.svelte',
			raison: 'le libellé d’un état d’idée, en filtre (`STATUTS_IDEE`, #lib/idees)',
			cles: statutsIdee,
		},
		{
			fichier: 'lib/components/FormulaireIdee.svelte',
			raison: 'le titre du formulaire, déclaré par l’entité (`IDEE`, #lib/entites/idee)',
			cles: entite('idee'),
		},
		{
			fichier: 'lib/components/FormulaireSondage.svelte',
			raison: 'le titre du formulaire, déclaré par l’entité (`SONDAGE`, #lib/entites/sondage)',
			cles: entite('sondage'),
		},
		{
			fichier: 'lib/components/FormulaireFaq.svelte',
			raison: 'le titre du formulaire, déclaré par l’entité (`FAQ`, #lib/entites/faq)',
			cles: entite('faq'),
		},
		{
			fichier: 'routes/(app)/faq/+page.svelte',
			raison: 'le bouton de création, déclaré par l’entité (`FAQ`, #lib/entites/faq)',
			cles: entite('faq', ['libelleNouveau']),
		},
		{
			fichier: 'lib/components/FormulaireAvis.svelte',
			raison:
				'le titre du formulaire (`AVIS`, #lib/entites/avis) et les deux réponses à la ' +
				'question de publication (`OPTIONS_ACCORD`, #lib/avis)',
			cles: () => [
				...entite('avis')(),
				...valeur('src/lib/avis.ts', 'OPTIONS_ACCORD', true).map((o) => o.label),
			],
		},
		{
			fichier: 'lib/components/PageCommunaute.svelte',
			raison: 'le bouton de dépôt d’un avis, déclaré par l’entité (`AVIS`, #lib/entites/avis)',
			cles: entite('avis', ['libelleNouveau']),
		},
		{
			fichier: 'lib/components/FormulaireAnnonce.svelte',
			raison:
				'le titre du formulaire (`ANNONCE`, #lib/entites/annonce), le type, la catégorie ' +
				'et l’état d’une annonce (#lib/annonces)',
			cles: () => [
				...entite('annonce')(),
				...typesAnnonce(),
				...categoriesAnnonce(),
				...statutsAnnonce(),
			],
		},
		{
			fichier: 'lib/components/OngletAnnonces.svelte',
			raison: 'les filtres et le tri des annonces (`TYPES_`, `CATEGORIES_`, `TRIS_ANNONCE`)',
			cles: () => [...typesAnnonce(), ...categoriesAnnonce(), ...libelles('TRIS_ANNONCE')()],
		},
		{
			fichier: 'lib/components/AnnonceCard.svelte',
			raison: 'l’état et la catégorie d’une annonce (`STATUTS_`, `CATEGORIES_ANNONCE`)',
			cles: () => [...statutsAnnonce(), ...categoriesAnnonce()],
		},
		{
			fichier: 'lib/annonces.ts',
			raison:
				'ce qui classe une annonce dans la gouttière : son type, traduit avant que ' +
				'l’émoji en soit retiré, et son abrégé (`classementAnnonce`)',
			cles: () => [
				...typesAnnonce(),
				...Object.values(valeur('src/lib/annonces.ts', 'MARQUES_ANNONCE', false)).map((m) => m[1]),
			],
		},
		{
			fichier: 'lib/components/ActionsActualite.svelte',
			raison: 'le nom du geste « Suite » (`SUITE`, #lib/gestes)',
			cles: () => [valeur('src/lib/gestes.ts', 'SUITE', true).libelle],
		},
		{
			fichier: 'lib/components/CarteActualite.svelte',
			raison: 'l’état et l’aide de l’épinglage (`OPTIONS_PUBLICATION`, #lib/options-publication)',
			cles: () =>
				valeur('src/lib/options-publication.ts', 'OPTIONS_PUBLICATION', true)
					.filter((o) => o.cle === 'epingle')
					.flatMap((o) => [o.etat, o.aide]),
		},
		{
			fichier: 'lib/components/SectionReceptionReponses.svelte',
			raison:
				'le titre d’un paramétrage illisible (`TITRE_PARAMETRAGE_ILLISIBLE`, #lib/chargement)',
			cles: () => [valeur('src/lib/chargement.ts', 'TITRE_PARAMETRAGE_ILLISIBLE', true)],
		},
		{
			fichier: 'lib/gestes-actualite.ts',
			raison:
				'le nom d’une affaire, dans la confirmation de promotion (`TICKET`, #lib/entites/ticket)',
			cles: entite('ticket', ['libelle']),
		},
	];
}
