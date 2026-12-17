// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-formulaire-dans-section.mjs` (#3452) : dans une page à
 * sections, un formulaire posé à la marge s'ouvre après elles toutes, loin du bouton
 * qui l'a déclenché (#852).
 */
import { autotest } from './lib-autotest.mjs';

export function autotestFormulaireDansSection(formulairesALaMarge) {
	const { cas, fin } = autotest('lint:section-formulaire', formulairesALaMarge);
	cas(
		'l’incident de #852 : un formulaire à la marge d’une page à sections',
		['FormulaireBail'],
		'<section>\n\t<h2>Baux</h2>\n</section>\n<FormulaireBail {lot} />\n',
	);
	cas(
		'le formulaire dans sa section : permis',
		[],
		'<section>\n\t<h2>Baux</h2>\n\t<FormulaireBail {lot} />\n</section>\n',
	);
	cas(
		'une section composant (`SectionX`) compte comme section',
		['FormulaireAnnonce', 'FormulaireAnnonce'],
		'<SectionQuand />\n<FormulaireAnnonce />\n<FormulaireAnnonce a />\n',
	);
	cas('une page sans section : hors sujet', null, '<div>\n<FormulaireBail />\n</div>\n');
	cas(
		'une section nommée seulement dans le script : hors sujet',
		null,
		'<script>\n\tconst x = "<section>";\n</script>\n<FormulaireBail />\n',
	);
	cas(
		'un formulaire commenté à la marge : ignoré',
		[],
		'<section>\n</section>\n<!--\n<FormulaireBail />\n-->\n',
	);
	cas(
		'un composant qui n’est pas un formulaire : ignoré',
		[],
		'<section></section>\n<Formulaire />\n',
	);
	fin();
}
