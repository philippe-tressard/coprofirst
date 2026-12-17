// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-formulaire-creation.mjs` (#3452) : créer s'ouvre dans la page
 * (`FormulaireCreation`), corriger dans une `<Modale edition>` (#367) ; le cadre ne
 * s'écrit pas à la main, et son choix ne se recopie pas hors de `CadreFormulaire`.
 */
import { autotest } from './lib-autotest.mjs';

export function autotestFormulaireCreation(defauts) {
	const { cas, fin } = autotest('lint:formulaires', defauts);
	cas(
		'un cadre de formulaire écrit à la main : refusé',
		['cadre-a-la-main'],
		'<div class="card largeur-saisie">\n\t<form on:submit={creer}>\n\t</form>\n</div>',
	);
	cas(
		'une carte de lecture au même cadre, sans `<form>` : permise',
		[],
		'<div class="card largeur-saisie">\n\t<p>Lot 12</p>\n</div>',
	);
	cas(
		'le choix du cadre recopié (02/09/2026) : refusé',
		['choix-recopie'],
		'<svelte:component this={edition ? Modale : FormulaireCreation} titre="x">',
	);
	cas(
		'dans l’autre sens aussi',
		['choix-recopie'],
		'{@const C = creer ? FormulaireCreation : Modale}',
	);
	cas(
		'#367 : une modale de création, en `<form>`',
		['modale-de-creation'],
		'<Modale titre="Nouvelle question" on:ferme>\n\t<form>\n\t</form>\n</Modale>',
	);
	cas(
		'la FAQ (31/08/2026) : des champs nus, sans `<form>`',
		['modale-de-creation'],
		'<Modale titre="Nouvelle question">\n\t<label class="field">Question <input /></label>\n</Modale>',
	);
	cas(
		'un composant qui porte un `<form>`, monté dans la modale',
		['modale-de-creation'],
		'<Modale titre="Fusionner">\n\t<FusionAffaires {a} />\n</Modale>',
		['FusionAffaires'],
	);
	cas(
		'la modale de correction se déclare `edition` : permise',
		[],
		'<Modale edition titre="Corriger">\n\t<form></form>\n</Modale>',
	);
	cas(
		'une confirmation sans champ : permise',
		[],
		'<Modale titre="Supprimer ?">\n\t<p>Sûr ?</p>\n</Modale>',
	);
	cas(
		'un filtre `<input>` nu dans une modale de lecture : permis',
		[],
		'<Modale titre="Historique">\n\t<input type="search" bind:value={q} />\n</Modale>',
	);
	cas(
		'le formulaire de la modale VOISINE n’est pas le sien',
		['modale-de-creation'],
		'<Modale titre="Supprimer ?"><p>Sûr ?</p></Modale>\n<Modale titre="Nouveau"><form></form></Modale>',
	);
	cas(
		'un motif cité en commentaire : permis',
		[],
		'<!-- <Modale titre="x"><form></form></Modale> -->\n<FormulaireCreation titre="x"><form></form></FormulaireCreation>',
	);
	fin();
}
