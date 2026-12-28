/**
 * Les clés calculées du domaine « affaires » (#3300) — affaires, Suites, fusion, kanban
 * et tableau de bord. Lues par `check-catalogue.mjs`, qui en décrit la forme : chaque
 * liste se LIT dans sa source, jamais recopiée.
 */

/** Une traduction égale à sa clé, voulue. */
export const IDENTIQUES = {
	Kanban: 'même mot dans les deux langues',
	//  La priorité haute, tampon invariable depuis #3643 (« ⚡ Urgente » avant).
	'⚡ Urgent': 'même mot dans les deux langues',
	//  La pastille Dossiers de l'accueil, au masculin depuis #3643 (« {n} urgente » avant).
	'{n} urgent': 'même mot dans les deux langues',
	kanban: 'même mot dans les deux langues',
	Date: 'même mot dans les deux langues',
	'❓ Question': 'même mot dans les deux langues',
	'🐛 Bug': 'même mot dans les deux langues',
	'contact@example.com': 'adresse d’exemple, réservée (RFC 2606) : elle ne se traduit pas',
};

/** Les valeurs d'un champ d'un objet littéral : `champ: 'valeur'`. */
function champs(source, champ) {
	return [...source.matchAll(new RegExp(`\\b${champ}:\\s*'([^']+)'`, 'g'))].map((m) => m[1]);
}

export function declarations({ lire, valeur }) {
	const tickets = () => valeur('src/lib/tickets.ts', 'STATUTS_TICKET', true);
	/** Les libellés du workflow (`STATUT_TICKET_LABELS`, #lib/tickets) : ses trois tables. */
	const statuts = () => [
		...tickets().map((s) => s.label),
		...[
			'STATUTS_TICKET_HISTORIQUES',
			'STATUTS_TICKET_SANS_CYCLE',
			'STATUTS_TICKET_PREPARES',
		].flatMap((nom) => Object.values(valeur('src/lib/tickets.ts', nom, true)).map((s) => s.label)),
	];
	/** Les options d'état, pastille comprise (`STATUT_TICKET_OPTIONS`, #lib/tickets). */
	const optionsStatut = () => tickets().map((s) => `${s.emoji} ${s.label}`);
	/** Le filtre de suivi (`statutsPresents`) : options, groupe « En cours », historiques. */
	const filtreSuivi = () => [
		...optionsStatut(),
		...valeur('src/lib/tickets.ts', 'GROUPES_SUIVI', true).map((g) => g.label),
		...Object.values(valeur('src/lib/tickets.ts', 'STATUTS_TICKET_HISTORIQUES', true)).map(
			(s) => s.label,
		),
	];
	/** `libelle`, `libelleNouveau`, `libelleModifier` d'une entité déclarée (#lib/entites). */
	const entite = (nom) => () => {
		const source = lire(`src/lib/entites/${nom}.ts`);
		return ['libelle', 'libelleNouveau', 'libelleModifier'].map((champ) => {
			const m = new RegExp(`^\\t${champ}:\\s*(?:'([^']*)'|"([^"]*)")`, 'm').exec(source);
			if (!m) throw new Error(`entites/${nom}.ts : « ${champ} » introuvable`);
			return m[1] ?? m[2];
		});
	};
	const ticket = entite('ticket');
	const kanban = () => valeur('src/lib/kanban.ts', 'KANBAN_COLS', true);
	const colonneVide = () => [valeur('src/lib/kanban.ts', 'MOT_COLONNE_VIDE')];
	const portee = () => valeur('src/lib/me-concerne.ts', 'OPTIONS_PORTEE', true).map((o) => o.label);
	/** La phrase d'une table écrite en morceaux concaténés : `NOM =\n\t'…' +\n\t'…';`. */
	const concatenee = (chemin, nom) => {
		const m = new RegExp(`${nom} =\\s*((?:'[^']*'\\s*\\+?\\s*)+);`).exec(lire(chemin));
		if (!m) throw new Error(`${chemin} : « ${nom} » introuvable`);
		return [...m[1].matchAll(/'([^']*)'/g)].map((x) => x[1]).join('');
	};
	return [
		{
			fichier: 'lib/components/ActionsTicket.svelte',
			raison: 'le geste « Suite » et sa forme courte (`SUITE`, #lib/gestes)',
			cles: () => {
				const suite = valeur('src/lib/gestes.ts', 'SUITE', true);
				return [suite.libelle, suite.court];
			},
		},
		{
			fichier: 'lib/components/ChoixSaisieAffaire.svelte',
			raison:
				'les deux modes de saisie, libellé et détail (`OPTIONS_SAISIE`), et le mode ' +
				'en vigueur (`LIBELLE_MODE`, #lib/saisie-affaire)',
			cles: () => [
				...valeur('src/lib/saisie-affaire.ts', 'OPTIONS_SAISIE', true).flatMap((o) => [
					o.label,
					o.desc,
				]),
				...Object.values(valeur('src/lib/saisie-affaire.ts', 'LIBELLE_MODE', true)),
			],
		},
		{
			fichier: 'lib/components/ComptesRendusAffaire.svelte',
			raison: 'le groupe « CS et présents » (`LIBELLE_CS_ET_PRESENTS`, #lib/points-conseil)',
			cles: () => [valeur('src/lib/points-conseil.ts', 'LIBELLE_CS_ET_PRESENTS')],
		},
		{
			fichier: 'lib/components/CorpsCarteTicket.svelte',
			raison: 'l’état avant et après d’une entrée du fil (`STATUT_TICKET_LABELS`, #lib/tickets)',
			cles: statuts,
		},
		{
			fichier: 'lib/components/FilMessagesTicket.svelte',
			raison: 'le geste de réponse, ouvert ou clos (`gesteReponse`, #lib/tickets)',
			cles: () => {
				const corps = /export function gesteReponse[\s\S]*?\n\}/.exec(lire('src/lib/tickets.ts'));
				if (!corps) throw new Error('tickets.ts : « gesteReponse » introuvable');
				return champs(corps[0], 'libelle');
			},
		},
		{
			fichier: 'lib/components/FiltresAffaires.svelte',
			raison:
				'les rangées Nature (`OPTIONS_FILTRE_NATURE`, #lib/tickets-categories), Suivi ' +
				'(`statutsPresents`, #lib/tickets) et Portée (`OPTIONS_PORTEE`, #lib/me-concerne)',
			cles: () => [
				...valeur('src/lib/tickets-categories.ts', 'NATURES', true).map(
					(n) => `${n.emoji} ${n.libelle}`,
				),
				...filtreSuivi(),
				...portee(),
			],
		},
		{
			fichier: 'lib/components/FormulaireTicket.svelte',
			raison:
				'le titre de la boîte et le nom de l’objet dans les toasts, déclarés par ' +
				'l’entité (`TICKET`, `PUBLICATION`, #lib/entites)',
			cles: () => [...ticket(), ...entite('publication')()],
		},
		{
			fichier: 'lib/components/HistoriqueDemandes.svelte',
			raison: 'l’état d’une demande de changement (`STATUT_DEMANDE_LABEL`, #lib/demandes)',
			cles: () => champs(lire('src/lib/demandes.ts'), 'libelle'),
		},
		{
			fichier: 'lib/components/KanbanTableauBord.svelte',
			raison: 'l’intitulé court d’une colonne (`KANBAN_COLS`) et la colonne vide (#lib/kanban)',
			cles: () => [...kanban().map((c) => c.labelCourt), ...colonneVide()],
		},
		{
			fichier: 'lib/components/VueKanbanAffaires.svelte',
			raison: 'l’intitulé d’une colonne (`KANBAN_COLS`) et la colonne vide (#lib/kanban)',
			cles: () => [...kanban().map((c) => c.label), ...colonneVide()],
		},
		{
			fichier: 'lib/components/MoyennesAffaires.svelte',
			raison:
				'le libellé d’une étape (`libelleEtape`, #lib/synthese) : le workflow, et ' +
				'l’étape propre à la synthèse',
			cles: () => [
				...statuts(),
				...[
					...lire('src/lib/synthese.ts').matchAll(/CLOSE_AVANT_REOUVERTURE\) return '([^']+)'/g),
				].map((m) => m[1]),
			],
		},
		{
			fichier: 'lib/components/PastillesAffaire.svelte',
			raison:
				'la priorité brève (`PRIORITE_BREVE`, #lib/tickets) et les marqueurs d’options ' +
				'(`OPTIONS_PUBLICATION`, #lib/options-publication : état et aide)',
			cles: () => {
				const options = valeur('src/lib/options-publication.ts', 'OPTIONS_PUBLICATION', true);
				const urgente = options.find((o) => o.cle === 'urgente');
				const brefs = [
					...lire('src/lib/tickets.ts').matchAll(/bref: `\$\{GLYPHE_URGENCE\} ([^`]+)`/g),
				];
				return [
					...brefs.map((m) => `${urgente.glyphe} ${m[1]}`),
					...options.flatMap((o) => [o.etat, o.aide]),
				];
			},
		},
		{
			fichier: 'lib/components/SectionsEquipementSuiviTicket.svelte',
			raison:
				'les états du suivi, pastille comprise (`STATUT_TICKET_OPTIONS`, #lib/tickets), ' +
				'l’aide du suivi d’une actualité (`AIDE_SUIVI_ACTUALITE`) et le nom de l’objet',
			cles: () => [
				...optionsStatut(),
				concatenee('src/lib/suivi-actualite.ts', 'AIDE_SUIVI_ACTUALITE'),
				ticket()[0],
			],
		},
		{
			fichier: 'lib/components/SectionsSpecifiquesTicket.svelte',
			raison:
				'les catégories, pastille, détail et aide comprises (`OPTIONS_CATEGORIE`), et ' +
				'la légende du carnet (`LEGENDE_CARNET`, #lib/tickets-categories)',
			cles: () => {
				const chemin = 'src/lib/tickets-categories.ts';
				const aide = /marqueAide: c\.carnet \? '([^']+)'/.exec(lire(chemin));
				if (!aide) throw new Error('tickets-categories.ts : « marqueAide » introuvable');
				return [
					...valeur(chemin, 'CATEGORIES_TICKET', true).flatMap((c) => [
						`${c.emoji} ${c.label}`,
						c.description,
					]),
					aide[1],
					concatenee(chemin, 'LEGENDE_CARNET'),
				];
			},
		},
		{
			fichier: 'lib/components/UrgencesAccueil.svelte',
			raison: 'le libellé d’une rubrique du fil (`NATURES_DU_FIL`, #lib/flux)',
			cles: () =>
				Object.values(valeur('src/lib/flux.ts', 'NATURES_DU_FIL', true)).map((n) => n.libelle),
		},
		{
			fichier: 'routes/(app)/tableau-de-bord/+page.svelte',
			raison:
				'la salutation (`salutation`, #lib/date), le titre du fil (`TITRE_FIL`, #lib/flux) ' +
				'et la pastille Portée (`OPTIONS_PORTEE`, #lib/me-concerne)',
			cles: () => {
				const corps = /export function salutation[\s\S]*?\n\}/.exec(lire('src/lib/date.ts'));
				if (!corps) throw new Error('date.ts : « salutation » introuvable');
				return [
					...[...corps[0].matchAll(/return '([^']+)'/g)].map((m) => m[1]),
					valeur('src/lib/flux.ts', 'TITRE_FIL'),
					...portee(),
				];
			},
		},
		{
			fichier: 'routes/(app)/tickets/+page.svelte',
			raison: 'le bouton de création, déclaré par l’entité (`TICKET`, #lib/entites/ticket)',
			cles: () => [ticket()[1]],
		},
		{
			fichier: 'routes/(app)/tickets/[id]/+page.svelte',
			raison:
				'le nom de l’objet (`TICKET`, #lib/entites/ticket) et le libellé de menu par ' +
				'défaut de la page Affaires (`navLabel`, #lib/pages)',
			cles: () => {
				const page = /href: '\/tickets',[\s\S]*?navLabel: '([^']+)'/.exec(lire('src/lib/pages.ts'));
				if (!page) throw new Error('pages.ts : « navLabel » de /tickets introuvable');
				return [ticket()[0], page[1]];
			},
		},
	];
}
