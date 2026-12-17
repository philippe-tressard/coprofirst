// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-manuel-profils.mjs` (#3452) : ce que le manuel dit de chaque
 * profil, confronté au code — les onglets réservés, les sections vues du résident, le
 * README qui n'énumère pas les catégories, les icônes d'une carte. Un écart se résume
 * au mot qui le distingue.
 */
import { autotest } from './lib-autotest.mjs';

const MOTS = [
	'ne le dit pas',
	'rien ne le déclare',
	'la preuve déclarée a disparu',
	'ne suit pas SECTIONS_ORDRE',
	'le titre de la table',
	'éteinte pour un résident',
	'la dit obligatoire',
	'énumère des catégories',
	'compte des catégories',
	"n'est pas documentée",
];
const mots = (ecarts) => ecarts.map((e) => MOTS.find((m) => e.includes(m)) ?? e);

const CARTE = (page, ...onglets) =>
	`<div class="ecran-card" data-page="${page}">` +
	onglets.map(([id, r]) => `<li data-onglet="${id}" data-reserve="${r}">`).join('') +
	'</div></section>';
const PAGES =
	"\t{\n\t\thref: '/mon-lot',\n\t\tonglets: [\n\t\t\t{\n\t\t\t\tid: 'carnet',\n\t\t\t\treserve: 'proprioOuCS',\n\t\t\t},\n\t\t\t{\n\t\t\t\tid: 'fiche',\n\t\t\t},\n\t\t],\n\t},\n";
const DECLAREES = {
	'/mon-lot#location': { reserve: 'bailleur', fichier: 'page.svelte', preuve: 'x' },
};
const ORDRE = ['titre', 'perimetre', 'equipement'];
const DECL = new Map([
	['titre', { requis: true, conseil: false }],
	['perimetre', { requis: false, conseil: false }],
	['equipement', { requis: false, conseil: true }],
]);
const LIGNES = [
	['titre', 'obligatoire'],
	['perimetre', 'facultative'],
	['equipement', 'conseil'],
];
const LIBELLES = ['Panne', 'Nuisance', 'Étude & travaux', 'Actualité'];
const TICKET =
	"\t\t{\n\t\t\tid: 'titre',\n\t\t\trequis: true,\n\t\t},\n" +
	"\t\t{\n\t\t\tid: 'equipement',\n\t\t\tinactivePour: {\n\t\t\t\tresident: 'conseil',\n\t\t\t},\n\t\t},\n" +
	"\t\t{\n\t\t\tid: 'perimetre',\n\t\t\tinactivePour: {\n\t\t\t\tlocataire: 'x',\n\t\t\t},\n\t\t},\n";
const CATEGORIES =
	'const AUTRE = [];\nexport const CATEGORIES_TICKET = [\n' +
	"\t{ value: 'panne', label: 'Panne' },\n" +
	"\t{ value: 'etude', label: 'Étude & travaux', reserveCS: true },\n" +
	"\t{ value: 'nuisance', label: 'Nuisance' },\n];\nexport const AUTRES = [\n\t{ value: 'hors', label: 'Hors' },\n];\n";

export function autotestManuelProfils(d) {
	const essais = {
		reserves: (html, preuveTenue = () => true) =>
			mots(
				d.ecartsReserves(d.reservesDePages(PAGES), d.cartesDuManuel(html), DECLAREES, preuveTenue),
			),
		lues: () => Object.fromEntries(d.reservesDePages(PAGES)),
		sections: (p) =>
			mots(
				d.ecartsSections({
					lignes: LIGNES,
					ordre: ORDRE,
					declarations: DECL,
					titreTable: 'Les trois sections',
					...p,
				}),
			),
		readme: (texte) => mots(d.ecartsReadme(texte, LIBELLES)),
		gestes: (code, manuel) => mots(d.gestesNonDocumentes(new Set(code), new Set(manuel))),
		declarations: (source) => Object.fromEntries(d.declarationsSections(source)),
		categories: (source) => d.categoriesDuCode(source),
		ecartsCategories: (annoncees, ouvertes) => d.ecartsCategories(annoncees, ouvertes).length,
		rangee: (source) => d.gestesDeRangee(source),
	};
	const { cas, fin } = autotest('lint:manuel-profils', (nom, ...args) => essais[nom](...args));

	//  1. Les onglets réservés.
	cas(
		'les réserves de `pages.ts` sont lues, l’onglet ouvert non',
		{ '/mon-lot#carnet': 'proprioOuCS' },
		'lues',
	);
	cas(
		'réservé dans le code, muet au manuel : refusé',
		['ne le dit pas'],
		'reserves',
		CARTE('/mon-lot'),
	);
	cas(
		'le manuel annonce une réserve que rien ne déclare : refusé',
		['rien ne le déclare'],
		'reserves',
		CARTE('/mon-lot', ['carnet', 'proprioOuCS'], ['fiche', 'admin']),
	);
	cas(
		'réserve écrite dans la page, preuve disparue : refusé',
		['la preuve déclarée a disparu'],
		'reserves',
		CARTE('/mon-lot', ['carnet', 'proprioOuCS'], ['location', 'bailleur']),
		() => false,
	);
	cas(
		'réserve écrite dans la page, mais pas celle que dit le manuel : refusé',
		['rien ne le déclare'],
		'reserves',
		CARTE('/mon-lot', ['carnet', 'proprioOuCS'], ['location', 'proprioOuCS']),
	);
	cas(
		'réserve écrite dans la page, preuve tenue : permis',
		[],
		'reserves',
		CARTE('/mon-lot', ['carnet', 'proprioOuCS'], ['location', 'bailleur']),
	);
	cas('manuel et code d’accord', [], 'reserves', CARTE('/mon-lot', ['carnet', 'proprioOuCS']));

	//  2. Les sections vues du résident.
	cas('table dans le désordre : refusé', ['ne suit pas SECTIONS_ORDRE'], 'sections', {
		lignes: [LIGNES[1], LIGNES[0], LIGNES[2]],
	});
	cas('titre qui compte faux : refusé', ['le titre de la table'], 'sections', {
		titreTable: 'Les quatorze sections du formulaire',
	});
	cas(
		'éteinte pour un résident, dite facultative : refusé',
		['éteinte pour un résident'],
		'sections',
		{ lignes: [LIGNES[0], LIGNES[1], ['equipement', 'facultative']] },
	);
	cas('dite obligatoire sans être requise : refusé', ['la dit obligatoire'], 'sections', {
		lignes: [LIGNES[0], ['perimetre', 'obligatoire'], LIGNES[2]],
	});
	cas('table conforme, titre juste', [], 'sections', {});
	cas('un titre sans nombre ne compte rien', [], 'sections', {
		titreTable: 'Les sections du formulaire',
	});

	//  2. Ce que `TICKET` déclare de chaque section.
	cas(
		'requise, éteinte pour un résident, ni l’un ni l’autre',
		{
			titre: { requis: true, conseil: false },
			equipement: { requis: false, conseil: true },
			perimetre: { requis: false, conseil: false },
		},
		'declarations',
		TICKET,
	);

	//  3. Les catégories d'un résident (#1540).
	cas(
		'les catégories ouvertes, sans `reserveCS`, lues dans `CATEGORIES_TICKET` seule',
		{ ouvertes: ['panne', 'nuisance'], libelles: ['Panne', 'Étude & travaux', 'Nuisance'] },
		'categories',
		CATEGORIES,
	);
	cas(
		'le manuel annonce une catégorie réservée : refusé',
		1,
		'ecartsCategories',
		['panne', 'etude'],
		['panne'],
	);
	cas('le manuel en tait une : refusé', 1, 'ecartsCategories', ['panne'], ['panne', 'nuisance']);
	cas(
		'l’ordre du manuel n’est pas celui du code : permis',
		0,
		'ecartsCategories',
		['panne', 'nuisance'],
		['nuisance', 'panne'],
	);
	cas(
		'les mêmes, dans un autre ordre : permis',
		0,
		'ecartsCategories',
		['nuisance', 'panne'],
		['panne', 'nuisance'],
	);

	//  4. Les gestes d'une rangée d'actions.
	cas(
		'`aria-label` en clair et traduit',
		['Archiver', 'Suivre'],
		'rangee',
		'<button aria-label="Archiver"></button><button aria-label={$t(\'Suivre\')}></button>',
	);
	cas(
		'un `aria-label` calculé n’est pas un geste lu',
		[],
		'rangee',
		'<button aria-label={libelle}></button>',
	);

	//  3 bis. Le README.
	cas(
		'trois catégories sur une ligne : refusé',
		['énumère des catégories'],
		'readme',
		'- Panne, Nuisance et Étude & travaux',
	);
	cas(
		'un nombre de catégories : refusé',
		['compte des catégories'],
		'readme',
		'Huit catégories au choix.',
	);
	cas(
		'deux libellés pour dire autre chose : permis',
		[],
		'readme',
		'Une affaire neuve (Étude & travaux) ou une Actualité.',
	);
	cas('« Panneau » n’est pas « Panne »', [], 'readme', 'Panneau, Nuisances, Actualités');

	//  4. Les icônes d'une carte.
	cas(
		'une icône du code absente du manuel : refusé',
		["n'est pas documentée"],
		'gestes',
		['Archiver', 'Suivre'],
		['Archiver'],
	);
	cas('toutes documentées', [], 'gestes', ['Archiver'], ['Archiver', 'Épingler']);
	fin();
}
