// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-intitules-section.mjs` (#3452) : un intitulé du cadre écrit en
 * dur — en clair, traduit, sur la ligne de la balise ou sur la suivante — est refusé ;
 * l'intitulé lu dans la table et une section hors du cadre restent permis ; un écran
 * déclaré hors cadre est écarté tant qu'il sert, et signalé quand il ne sert plus.
 */
import { autotest } from './lib-autotest.mjs';

const CADRE = new Set(['Titre', 'Pièces jointes']);
const HORS = { 'components/Affiche.svelte': 'un document imprimé' };

export function autotestIntitulesSection(relever) {
	const { cas, fin } = autotest('lint:intitules-section', (sources, horsCadre = {}) =>
		relever(Object.entries(sources), CADRE, horsCadre),
	);
	cas(
		'un intitulé du cadre en clair : refusé',
		{ endur: ['src/a.svelte:1  titre="Titre"'], mortes: [] },
		{ 'a.svelte': '<SectionFormulaire titre="Titre">' },
	);
	cas(
		'traduit : refusé aussi',
		{ endur: ['src/a.svelte:2  titre="Pièces jointes"'], mortes: [] },
		{ 'a.svelte': '<p />\n<SectionFormulaire titre={$t(\'Pièces jointes\')} pour="x">' },
	);
	cas(
		'traduit par une clé à contexte : refusé aussi (#4379)',
		{ endur: ['src/a.svelte:1  titre="Titre"'], mortes: [] },
		{ 'a.svelte': "<SectionFormulaire titre={$t('Titre|rubrique')}>" },
	);
	cas(
		'l’attribut sur la ligne suivant la balise : refusé',
		{ endur: ['src/a.svelte:2  titre="Titre"'], mortes: [] },
		{ 'a.svelte': '<SectionFormulaire\n\ttitre="Titre"\n>' },
	);
	cas(
		'l’intitulé lu dans la table : permis',
		{ endur: [], mortes: [] },
		{ 'a.svelte': '<SectionFormulaire titre={SECTIONS_LIBELLE.titre}>' },
	);
	cas(
		'une section hors du cadre : permise',
		{ endur: [], mortes: [] },
		{ 'a.svelte': '<SectionFormulaire titre="Le contrat">' },
	);
	cas(
		'l’écran hors cadre qui sert : écarté',
		{ endur: [], mortes: [] },
		{ 'lib/components/Affiche.svelte': '<SectionFormulaire titre="Titre">' },
		HORS,
	);
	cas(
		'l’écran hors cadre qui ne sert plus : signalé',
		{ endur: [], mortes: ['components/Affiche.svelte'] },
		{ 'lib/components/Affiche.svelte': '<SectionFormulaire titre="Format">' },
		HORS,
	);
	cas(
		'l’écran hors cadre disparu : signalé',
		{ endur: [], mortes: ['components/Affiche.svelte'] },
		{},
		HORS,
	);
	fin();
}
