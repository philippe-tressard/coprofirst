// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-libelles-soumission.mjs` (#3452) : le bouton de soumission
 * d'un formulaire dit « Enregistrer », et « Enregistrement… » pendant l'envoi (#396) ;
 * dans un formulaire qui s'ouvre, « Annuler » est à côté, et avant lui.
 */
import { autotest } from './lib-autotest.mjs';

const ANNULER = '<button type="button" class="btn btn-outline">Annuler</button>';
const ENREGISTRER = '<button type="submit" class="btn btn-primary">Enregistrer</button>';
const verbe = (regles, src) => regles.ecartsDeVerbe(regles.boutonsDeSoumission(src));

export function autotestLibellesSoumission(regles) {
	const essais = {
		boutons: (src) => regles.boutonsDeSoumission(src).map((b) => b.ligne),
		herite: regles.heriteSonPied,
		verbe: (src) => verbe(regles, src),
		annuler: regles.ecartsAnnuler,
	};
	const { cas, fin } = autotest('lint:soumission', (nom, ...args) => essais[nom](...args));
	//  Le relevé des boutons de soumission.
	cas('un `type="submit"` est relevé', [2], 'boutons', `<form>\n${ENREGISTRER}\n</form>`);
	cas(
		'un `btn-primary` dans `.form-actions` est relevé',
		[2],
		'boutons',
		'<div class="form-actions">\n<button class="btn btn-primary" on:click={go}>Enregistrer</button>\n</div>',
	);
	cas(
		'`class:btn-primary` aussi (#1571)',
		[1],
		'boutons',
		'<div class="form-actions"><button class:btn-primary={vrai}>Enregistrer</button></div>',
	);
	cas(
		'un `btn-primary` hors rangée d’actions : non relevé',
		[],
		'boutons',
		'<button class="btn-primary">Voir</button>',
	);
	cas(
		'un `>` dans une expression ne coupe pas la balise',
		[1],
		'boutons',
		'<button type="submit" on:click={() => a > b}>Enregistrer</button>',
	);
	cas(
		'la fermante coupée par Prettier (#419)',
		[1],
		'boutons',
		'<button type="submit" class="btn">Enregistrer</button\n>',
	);
	//  A. Un formulaire hérite-t-il de son pied ?
	cas('il monte `PiedFormulaire` (#822)', true, 'herite', '<PiedFormulaire enCours={e} />');
	cas('il enveloppe un autre formulaire (#852)', true, 'herite', '<FormulaireBail {lot} />');
	cas(
		'ni l’un ni l’autre : il rédige le sien',
		false,
		'herite',
		'<button class="btn">Valider</button>',
	);
	//  B. Le verbe commun.
	cas('« Enregistrer » : permis', [], 'verbe', `<form>${ENREGISTRER}</form>`);
	cas(
		'au repos et pendant l’envoi : permis',
		[],
		'verbe',
		"<button type=\"submit\">{envoi ? 'Enregistrement…' : 'Enregistrer'}</button>",
	);
	cas(
		'un verbe métier (#396) : refusé',
		['l. 1 : « Publier »'],
		'verbe',
		'<button type="submit" class="btn">Publier</button>',
	);
	cas(
		'un verbe métier dans l’expression : refusé',
		['l. 1 : « Envoi… »'],
		'verbe',
		"<button type=\"submit\">{envoi ? 'Envoi…' : 'Enregistrer'}</button>",
	);
	cas(
		'aucun libellé lisible : signalé, jamais compté juste',
		['l. 1 : aucun libellé lisible — contrôle impossible'],
		'verbe',
		'<button type="submit">{libelle}</button>',
	);
	cas(
		'les attributs d’une balise imbriquée ne sont pas des libellés',
		[],
		'verbe',
		'<button type="submit"><span class="spinner" aria-hidden="true"></span>Enregistrer</button>',
	);
	//  C. « Annuler », à côté et avant, dans un formulaire qui s'ouvre.
	const ouvert = (rangee) =>
		`<FormulaireCreation titre="x">\n<div class="form-actions">\n${rangee}\n</div>\n</FormulaireCreation>`;
	cas(
		'« Annuler » puis « Enregistrer » : permis',
		[],
		'annuler',
		ouvert(`${ANNULER}\n${ENREGISTRER}`),
	);
	cas(
		'« Annuler » après : refusé',
		['l. 2 : « Annuler » est APRÈS « Enregistrer » — il vient avant'],
		'annuler',
		ouvert(`${ENREGISTRER}\n${ANNULER}`),
	);
	cas(
		'sans « Annuler » : refusé',
		["l. 2 : pas de bouton « Annuler » à côté d'« Enregistrer »"],
		'annuler',
		ouvert(ENREGISTRER),
	);
	cas(
		'dans un `CadreFormulaire` aussi (06/09/2026)',
		["l. 2 : pas de bouton « Annuler » à côté d'« Enregistrer »"],
		'annuler',
		`<CadreFormulaire>\n<div class="form-actions">${ENREGISTRER}</div>\n</CadreFormulaire>`,
	);
	cas(
		'un panneau de réglages permanent n’a rien à annuler',
		[],
		'annuler',
		`<div class="form-actions">${ENREGISTRER}</div>`,
	);
	cas(
		'une rangée sans bouton primaire n’est pas une soumission',
		[],
		'annuler',
		ouvert('<button class="btn">Exporter</button>'),
	);
	cas(
		'une rangée hors de la zone qui s’ouvre : non examinée',
		[],
		'annuler',
		`<FormulaireCreation titre="x">\n</FormulaireCreation>\n<div class="form-actions">${ENREGISTRER}</div>`,
	);
	fin();
}
