// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-consignes.mjs` (#3452) : les décisions de `lib-consignes.mjs` —
 * une liste recopiée qui a dérivé, un compte recopié, une formulation périmée — éprouvées
 * sur des consignes écrites ici, avec les VRAIES tables du contrôle (`FORMULATIONS`, la
 * notion des sections). Un écart se résume au mot qui le distingue.
 */
import { autotest } from './lib-autotest.mjs';
import {
	ecartsFormulations,
	ecartsNombre,
	ecartsNotion,
	enumere,
	paragraphes,
	tableauxEtBlocs,
} from './lib-consignes.mjs';

const MOTS = ['sans nommer', 'recopie le nombre', 'formulation périmée'];
const mots = (ecarts) => ecarts.map((e) => MOTS.find((m) => e.includes(m)) ?? e);
const fichier = (texte) => [{ relatif: 'consigne.md', texte }];

//  Une notion écrite ici, de la forme de celles du contrôle : sa liste fait foi.
const CRONS = ['bascule.sh', 'maintenance.sh', 'health-watch.sh'];
const notion = (portions) => ({
	nom: 'crons root',
	ou: 'infra/points-entree',
	pourquoi: 'une table recopiée se périme',
	declencheur: enumere,
	portions,
});

export function autotestConsignes({ formulations, nombre }) {
	const essais = {
		notion: (texte, portions) => {
			const { concernes, ecarts } = ecartsNotion(notion(portions), CRONS, fichier(texte));
			return { concernes, ecarts: mots(ecarts) };
		},
		nombre: (texte, compte = 14) => mots(ecartsNombre(nombre, compte, fichier(texte))),
		formulation: (texte) => mots(ecartsFormulations(fichier(texte), formulations)),
		portions: (texte) => tableauxEtBlocs(texte).length,
		paragraphes: (texte) => paragraphes(texte).length,
	};
	const { cas, fin } = autotest('lint:consignes', (nom, ...args) => essais[nom](...args));

	//  Une liste recopiée.
	cas(
		'une table qui en nomme deux sur trois : refusée',
		{ concernes: 1, ecarts: ['sans nommer'] },
		'notion',
		'| Cron | Rôle |\n| bascule.sh | x |\n| maintenance.sh | y |\n',
		tableauxEtBlocs,
	);
	cas(
		'une table complète : permise',
		{ concernes: 1, ecarts: [] },
		'notion',
		'| bascule.sh | maintenance.sh | health-watch.sh |\n',
		tableauxEtBlocs,
	);
	cas(
		'un élément cité pour l’expliquer : pas une table',
		{ concernes: 0, ecarts: [] },
		'notion',
		'C’est `health-watch.sh` qui alerte.\n',
		tableauxEtBlocs,
	);
	cas(
		'la table incomplète, l’absent cité ailleurs : refusée quand même',
		{ concernes: 1, ecarts: ['sans nommer'] },
		'notion',
		'Lire `health-watch.sh` d’abord.\n\n| bascule.sh | maintenance.sh |\n',
		tableauxEtBlocs,
	);
	cas(
		'lue en paragraphes : une énumération en prose incomplète est refusée',
		{ concernes: 1, ecarts: ['sans nommer'] },
		'notion',
		'Les crons sont bascule.sh et maintenance.sh.\n\nAilleurs : health-watch.sh.',
		paragraphes,
	);
	cas(
		'un bloc de code et une table : deux portions',
		2,
		'portions',
		'```\na\n```\n\ntexte\n\n| a |\n',
	);
	cas('les paragraphes se séparent par une ligne vide', 3, 'paragraphes', 'a\n\nb\n \nc');

	//  Un compte recopié (#1541).
	cas(
		'« les treize sections » : refusé',
		['recopie le nombre'],
		'nombre',
		'Remplir les treize sections.',
	);
	cas(
		'« les 14 sections » : refusé, juste ou faux',
		['recopie le nombre'],
		'nombre',
		'Les 14 sections.',
	);
	cas(
		'un nombre sur la ligne du renvoi : refusé',
		['recopie le nombre'],
		'nombre',
		'**quatorze**, dans l’ordre de `SECTIONS_ORDRE`.',
	);
	cas(
		'« trois sections entrent » raconte un changement : permis',
		[],
		'nombre',
		'Trois sections entrent.',
	);
	cas('le renvoi sans compte : permis', [], 'nombre', 'Dans l’ordre de `SECTIONS_ORDRE`.');
	cas(
		'le seuil suit le compte réel',
		['recopie le nombre'],
		'nombre',
		'Trois sections entrent.',
		6,
	);

	//  Les formulations périmées — la vraie table.
	cas('`API_VERSION` : refusée', ['formulation périmée'], 'formulation', 'Lire `API_VERSION`.');
	cas(
		'le pré-check « avant le push » : refusé',
		['formulation périmée'],
		'formulation',
		'Lancer le pré-check avant le push.',
	);
	cas('une consigne à jour : permise', [], 'formulation', 'Nommer le fichier de tests.');
	fin();
}
