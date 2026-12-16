// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-description-unique.mjs` (#3452) : un éditeur riche monté sous
 * un intitulé Description — écrit, traduit, nommé par la table, ou « Message » — est
 * refusé ; un éditeur sous un autre intitulé, ou trop loin du sien, reste permis ; une
 * exception déclarée qui ne sert plus fait échouer.
 */
import { autotest } from './lib-autotest.mjs';

const EDITEUR = '<RichEditor bind:value={texte} />';

export function autotestDescriptionUnique({ relever, ecartsDe }) {
	const { cas, verifier, fin } = autotest('lint:description-unique', (sources) => {
		const { editeurs, fautifs } = relever(Object.entries(sources));
		return { editeurs, fautifs: [...fautifs] };
	});
	cas(
		'un intitulé écrit « Description » : refusé',
		{ editeurs: 1, fautifs: ['a.svelte'] },
		{
			'a.svelte': `<SectionFormulaire titre="Description">${EDITEUR}`,
		},
	);
	cas(
		'un intitulé traduit : refusé',
		{ editeurs: 1, fautifs: ['a.svelte'] },
		{
			'a.svelte': `<SectionFormulaire titre={$t('Description')}>${EDITEUR}`,
		},
	);
	cas(
		'un intitulé lu dans la table : refusé',
		{ editeurs: 1, fautifs: ['a.svelte'] },
		{
			'a.svelte': `<h3>{SECTIONS_LIBELLE.description}</h3>${EDITEUR}`,
		},
	);
	cas(
		'un texte de balise « Description » : refusé',
		{ editeurs: 1, fautifs: ['a.svelte'] },
		{
			'a.svelte': `<h3>Description</h3>${EDITEUR}`,
		},
	);
	cas(
		'« Message » (l’annonce de hall) : refusé',
		{ editeurs: 1, fautifs: ['a.svelte'] },
		{
			'a.svelte': `<SectionFormulaire titre="Message">${EDITEUR}`,
		},
	);
	cas(
		'une « Réponse » de FAQ : permise',
		{ editeurs: 1, fautifs: [] },
		{
			'a.svelte': `<SectionFormulaire titre="Réponse">${EDITEUR}`,
		},
	);
	cas(
		'un intitulé à 300 caractères (aide, attributs) : refusé',
		{ editeurs: 1, fautifs: ['a.svelte'] },
		{
			'a.svelte': `<h3>Description</h3>${' '.repeat(300)}${EDITEUR}`,
		},
	);
	cas(
		'un intitulé à plus de 600 caractères : permis',
		{ editeurs: 1, fautifs: [] },
		{
			'a.svelte': `<h3>Description</h3>${' '.repeat(600)}${EDITEUR}`,
		},
	);
	cas(
		'deux éditeurs comptés, un seul fautif',
		{ editeurs: 2, fautifs: ['b.svelte'] },
		{
			'a.svelte': EDITEUR,
			'b.svelte': `<h3>Description</h3>${EDITEUR}`,
		},
	);
	verifier(
		'un fautif déclaré passe ; une exception morte fait échouer',
		[
			'b.svelte : une Description montée à la main — passer par <SectionDescription>',
			'c.svelte : exception déclarée qui ne sert plus (raison) — la retirer',
		],
		ecartsDe(new Set(['a.svelte', 'b.svelte']), { 'a.svelte': 'raison', 'c.svelte': 'raison' }),
	);
	fin();
}
