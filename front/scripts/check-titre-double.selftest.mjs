// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-titre-double.mjs` (#3452) : les porteurs d'intitulé se
 * CALCULENT — section rendue, défaut de prop, repli traduit, même conditionnel — et un
 * porteur posé sous une section homonyme, même traduite, est refusé ; `titre=""`, la
 * lecture seule, une section d'un autre nom et une section sans titre restent permis.
 */
import { autotest } from './lib-autotest.mjs';

const PORTEURS_SOURCES = {
	'lib/components/SectionDiffusion.svelte':
		'<SectionFormulaire titre="Diffusion">…</SectionFormulaire>',
	'lib/components/PerimetrePicker.svelte': "<script>export let titre = 'Périmètre';</script>",
	'lib/components/DestinatairePicker.svelte':
		"<script>export let titre;</script>\n<label>{titre ?? $t('Destinataires')}</label>",
	'lib/components/FichiersUpload.svelte':
		"<script>$: _titre =\n\ttitre ??\n\t(photos ? $t('Photos') : $t('Documents'));</script>",
	'lib/components/Neutre.svelte': '<p>rien</p>',
	//  Le titre d'un AUTRE objet (`ticket?.titre ?? …`) n'est pas un défaut de prop.
	'lib/components/Fil.svelte': "<Ariane courant={ticket?.titre ?? $t('Affaire')} />",
};

const ERREUR = (ligne, porteur, titre) =>
	`a.svelte:${ligne} — <${porteur}> sous la section « ${titre} » : ` +
	"il pose DÉJÀ cet intitulé, qui s'affichera une seconde fois en dessous.";

export function autotestTitreDouble({ porteursDIntitule, relever }) {
	const porteurs = porteursDIntitule(Object.entries(PORTEURS_SOURCES));
	const { cas, verifier, fin } = autotest(
		'lint:titre-double',
		(texte) => relever([['a.svelte', texte]], porteurs).erreurs,
	);
	verifier(
		'les porteurs se calculent, des quatre façons',
		{
			SectionDiffusion: ['diffusion'],
			PerimetrePicker: ['périmètre'],
			DestinatairePicker: ['destinataires'],
			FichiersUpload: ['photos', 'documents'],
		},
		Object.fromEntries([...porteurs].map(([nom, titres]) => [nom, [...titres]])),
	);
	cas(
		'un porteur sous sa section homonyme : refusé',
		[ERREUR(2, 'PerimetrePicker', 'Périmètre')],
		'<SectionFormulaire titre="Périmètre">\n\t<PerimetrePicker bind:valeur />\n</SectionFormulaire>',
	);
	cas(
		'la section traduite : refusée aussi',
		[ERREUR(2, 'FichiersUpload', 'Photos')],
		'<SectionFormulaire titre={$t(\'Photos\')}>\n\t<FichiersUpload mode="photos" />\n</SectionFormulaire>',
	);
	cas(
		'une section rendue par le composant, enveloppée deux fois : refusée',
		[ERREUR(1, 'SectionDiffusion', 'Diffusion')],
		'<SectionFormulaire titre="Diffusion"><SectionDiffusion /></SectionFormulaire>',
	);
	cas(
		'titre="" sur le porteur : permis',
		[],
		'<SectionFormulaire titre="Périmètre"><PerimetrePicker titre="" /></SectionFormulaire>',
	);
	cas(
		'en lecture seule : permis',
		[],
		'<SectionFormulaire titre="Photos"><FichiersUpload readonly /></SectionFormulaire>',
	);
	cas(
		'sous une section d’un autre nom : permis',
		[],
		'<SectionFormulaire titre="Lieu"><PerimetrePicker /></SectionFormulaire>',
	);
	cas(
		'sous une section sans titre : permis',
		[],
		'<SectionFormulaire titre=""><PerimetrePicker /></SectionFormulaire>',
	);
	verifier(
		'les sections sont comptées',
		2,
		relever(
			[
				[
					'a.svelte',
					'<SectionFormulaire titre="A"></SectionFormulaire><SectionFormulaire></SectionFormulaire>',
				],
			],
			porteurs,
		).sectionsVues,
	);
	fin();
}
