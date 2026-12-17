// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-cadre-geste.mjs` (#3452) : un formulaire qui CONNAÎT le geste
 * (`modeEdition`, ou `export let edition`) pose son cadre par `<CadreFormulaire>` ;
 * celui qui ne le connaît pas n'est pas jugé (les deux doctrines, 06/09/2026).
 */
import { autotest } from './lib-autotest.mjs';

const EXCEPTIONS = { 'FormulaireDeclare.svelte': 'écart déclaré, avec son ticket' };

export function autotestCadreGeste({ estFormulaire, releve, sansCommentaires }) {
	const essais = {
		releve: (...fichiers) =>
			releve(
				fichiers.map(([nom, src]) => [nom, sansCommentaires(src)]),
				EXCEPTIONS,
			),
		estFormulaire,
	};
	const { cas, fin } = autotest('lint:cadre-geste', (nom, ...args) => essais[nom](...args));
	const bilan = (examines, conformes, fautifs = [], exceptionsUtiles = []) => ({
		examines,
		conformes,
		fautifs,
		exceptionsUtiles,
	});

	cas(
		'connaît le geste (`modeEdition`) et rend la boîte seule : refusé',
		bilan(1, 0, ['FormulaireBail.svelte']),
		'releve',
		[
			'FormulaireBail.svelte',
			'<script>export let modeEdition = false;</script>\n<FormulaireCreation />',
		],
	);
	cas(
		'connaît le geste (`export let edition`) sans cadre : refusé',
		bilan(1, 0, ['FormulaireLot.svelte']),
		'releve',
		[
			'FormulaireLot.svelte',
			'<script>export let edition = false;</script>\n<FormulaireCreation />',
		],
	);
	cas(
		'le cadre cité en COMMENTAIRE ne compte pas : refusé',
		bilan(1, 0, ['FormulaireLot.svelte']),
		'releve',
		[
			'FormulaireLot.svelte',
			'<script>export let edition;</script>\n<!-- <CadreFormulaire> -->\n<FormulaireCreation />',
		],
	);
	cas('connaît le geste et pose `<CadreFormulaire>` : conforme', bilan(1, 1), 'releve', [
		'FormulaireBail.svelte',
		'<script>export let modeEdition;</script>\n<CadreFormulaire {edition}>…</CadreFormulaire>',
	]);
	cas(
		'`<CadreFormulaireBis>` n’est pas le cadre : refusé',
		bilan(1, 0, ['FormulaireBail.svelte']),
		'releve',
		['FormulaireBail.svelte', '<script>export let modeEdition;</script>\n<CadreFormulaireBis />'],
	);
	cas('ne connaît pas le geste : hors du contrôle', bilan(0, 0), 'releve', [
		'FormulaireContrat.svelte',
		'<FormulaireCreation />',
	]);
	cas('`editionnable` n’est pas `export let edition`', bilan(0, 0), 'releve', [
		'FormulaireContrat.svelte',
		'<script>export let editionnable;</script>',
	]);
	cas(
		'un écart déclaré sert, il n’est pas fautif',
		bilan(1, 0, [], ['FormulaireDeclare.svelte']),
		'releve',
		[
			'FormulaireDeclare.svelte',
			'<script>export let modeEdition;</script>\n<FormulaireCreation />',
		],
	);
	cas('les `Formulaire*.svelte` sont lus', true, 'estFormulaire', 'FormulaireBail.svelte');
	cas('la boîte elle-même ne l’est pas', false, 'estFormulaire', 'FormulaireCreation.svelte');
	cas('un autre composant ne l’est pas', false, 'estFormulaire', 'CadreFormulaire.svelte');
	cas('un module `.ts` ne l’est pas', false, 'estFormulaire', 'FormulaireBail.ts');
	fin();
}
