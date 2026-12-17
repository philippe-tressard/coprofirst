// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-pied-formulaire.mjs` (#3452) : un pied de formulaire ne
 * s'écrit pas à la main, son verbe reste générique, et son bouton n'est jamais un
 * `submit` hors de tout `<form>` (#1132). Les huit cas de `pieds` sont ceux de
 * l'ancien autotest maison, qu'il remplace.
 */
import { autotest } from './lib-autotest.mjs';

const PAIRE =
	'<button type="button" class="btn btn-outline">Annuler</button>\n<button class="btn btn-primary">Enregistrer</button>';
const PIED_SAIN =
	"{libelle ?? $t('Enregistrer')}\n{enCours ? $t('Enregistrement…') : x}\n{libelleAnnuler ?? $t('Annuler')}";

export function autotestPiedFormulaire(regles) {
	const { cas, fin } = autotest('lint:pied-formulaire', (nom, ...args) => regles[nom](...args));
	//  `pieds` — la paire écrite à la main.
	cas(
		'le motif écrit neuf fois : refusé',
		[1],
		'pieds',
		`<div class="form-actions">\n${PAIRE}\n</div>`,
	);
	cas(
		'un seul bouton : permis',
		[],
		'pieds',
		'<div class="form-actions">\n<button class="btn">Fermer</button>\n</div>',
	);
	cas(
		'« Annuler » seul : permis',
		[],
		'pieds',
		'<div class="form-actions">\n<button class="btn">Annuler</button>\n</div>',
	);
	cas(
		'le pied resté sous `.modal-footer` (#1329) : refusé',
		[1],
		'pieds',
		`<div class="modal-footer">\n${PAIRE}\n</div>`,
	);
	cas(
		'l’appel au composant : permis',
		[],
		'pieds',
		'<PiedFormulaire enCours={saving} on:annule />',
	);
	cas(
		'sa propre prose en commentaire : permise',
		[],
		'pieds',
		'<!--  `<div class="form-actions">` avec Annuler et Enregistrer : refusé -->',
	);
	cas(
		'la dixième copie, sous sa propre classe (`-actions`) : refusée',
		[2],
		'pieds',
		'<p>x</p>\n<div class="options-actions">\n<button class="btn btn-primary btn-sm">Enregistrer</button>\n<button class="btn btn-outline btn-sm">Annuler</button>\n</div>',
	);
	cas(
		'une rangée qui ne parle pas d’actions : non examinée',
		[],
		'pieds',
		`<div class="cases">\n${PAIRE}\n</div>`,
	);
	//  `replisFaux` — le verbe commun vit dans le repli du composant.
	cas('les trois replis au verbe commun : permis', [], 'replisFaux', PIED_SAIN);
	cas(
		'un repli disparu : refusé',
		[['libelleAnnuler', null, 'Annuler']],
		'replisFaux',
		PIED_SAIN.replace("libelleAnnuler ?? $t('Annuler')", 'libelleAnnuler'),
	);
	cas(
		'un verbe métier en repli : refusé',
		[['libelle', 'Valider', 'Enregistrer']],
		'replisFaux',
		PIED_SAIN.replace("$t('Enregistrer')", "$t('Valider')"),
	);
	cas(
		'le verbe de l’attente changé : refusé',
		[['enCours', 'Patientez', 'Enregistrement…']],
		'replisFaux',
		PIED_SAIN.replace('Enregistrement…', 'Patientez'),
	);
	//  `libellesPasses` — aucun appelant ne rétablit son verbe.
	cas(
		'un écran qui passe son verbe : refusé',
		['libelle'],
		'libellesPasses',
		'<PiedFormulaire libelle="Publier" on:annule />',
	);
	cas(
		'son « Annuler » à lui : refusé',
		['libelleAnnuler'],
		'libellesPasses',
		'<PiedFormulaire\n\tlibelleAnnuler="Fermer"\n\tenCours={e}\n/>',
	);
	cas(
		'l’appel sans verbe : permis',
		[],
		'libellesPasses',
		'<PiedFormulaire enCours={e} on:annule />',
	);
	//  `boutonsInertes` — #1132 : un `submit` sans `<form>` ne fait rien.
	cas(
		'l’incident de #1132 : `enregistre` sans `<form>` ni `soumission={false}`',
		[2],
		'boutonsInertes',
		'<div>\n<PiedFormulaire on:enregistre={creer} on:annule />\n</div>',
	);
	cas(
		'dans un `<form>` ouvert : permis',
		[],
		'boutonsInertes',
		'<form on:submit|preventDefault={creer}>\n<PiedFormulaire on:enregistre={creer} />\n</form>',
	);
	cas(
		'après un `<form>` refermé : refusé',
		[3],
		'boutonsInertes',
		'<form>\n</form>\n<PiedFormulaire on:enregistre={creer} />',
	);
	cas(
		'`soumission={false}` : permis',
		[],
		'boutonsInertes',
		'<PiedFormulaire soumission={false} on:enregistre={c} />',
	);
	cas('sans écouter `enregistre` : permis', [], 'boutonsInertes', '<PiedFormulaire on:annule />');
	cas(
		'un `<form>` cité en commentaire ne compte pas',
		[2],
		'boutonsInertes',
		'<!-- il compte sur le <form> parent -->\n<PiedFormulaire on:enregistre={c} />',
	);
	fin();
}
