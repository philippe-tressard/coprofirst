#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Garde-fou — **une spec lit une section d'écran par `e2e/sections.ts`, jamais
 * par un sélecteur recopié.**
 *
 * ## Le défaut (#3450, 13/12/2026)
 *
 * Dix specs recopiaient la lecture d'une section, huit dans une fonction `section` : la
 * `section.section-formulaire` qui porte un intitulé, ou la
 * `section.annuaire-section` qui porte un titre. Les copies divergeaient déjà —
 * la balise omise ici, le titre exact là —, et un balisage de `SectionFormulaire`
 * qui change se serait corrigé dans dix fichiers. Elles passent par
 * `sectionFormulaire` et `sectionAnnuaire` (`e2e/sections.ts`).
 *
 * ## Ce qu'il vérifie
 *
 * Toute ligne de CODE d'une spec (`front/e2e`) qui écrit un sélecteur de
 * `.section-formulaire` ou de `.annuaire-section`. La porte doit l'écrire
 * (témoin). Une classe posée sur un élément (`className = 'section-formulaire'`)
 * n'est pas un sélecteur : elle n'a pas de point.
 *
 * Lancer : node scripts/check-sections-e2e.mjs [--selftest]
 */
import {
	controler,
	fichiersSources,
	lignesPortant,
	plancherAtteint,
} from './lib-source-unique.mjs';

const RACINE = 'e2e';
const EXTENSIONS = ['.ts'];
const PORTE = 'e2e/sections.ts';

/** Cas zéro : `front/e2e` portait plus de 300 fichiers `.ts` le 16/12/2026. */
const PLANCHER = 200;

const MOTIF = /['"`](?:section)?\.(?:section-formulaire|annuaire-section)\b/;

/** Les lignes de code d'une spec qui écrivent le sélecteur d'une section, commentaires neutralisés. */
const fautes = lignesPortant(MOTIF);

const cas = [
	["\tpage.locator('section.section-formulaire', {", 1],
	["\tconst suivi = page.locator('.section-formulaire', {", 1],
	["\tpage.locator('section.annuaire-section', {", 1],
	['\tpage.locator(`section.section-formulaire`)', 1],
	//  Par la porte, une classe posée, un commentaire : rien.
	["\tconst s = sectionFormulaire(page, 'Destinataires');", 0],
	["\t\tsection.className = 'section-formulaire pliee';", 0],
	['/*  Le témoin porte la structure réelle — `.section-formulaire > .section-pliee` */', 0],
	["\t//  jamais `page.locator('.section-formulaire')` : la porte", 0],
];

const selftest = process.argv.includes('--selftest');
const lus = fichiersSources(RACINE, EXTENSIONS).length;
if (!selftest && !plancherAtteint('Sections des specs', lus, PLANCHER)) process.exit(1);

process.exit(
	controler({
		racine: RACINE,
		extensions: EXTENSIONS,
		temoin: PORTE,
		exceptions: {},
		fautes,
		cas,
		ok: 'Sections des specs : aucune lue hors de `e2e/sections.ts`',
		ko: 'section(s) d’écran lue(s) par un sélecteur recopié dans front/e2e',
		conseil:
			'Une spec lit une section par `e2e/sections.ts` :\n' +
			'  `sectionFormulaire(page | formulaire, titre)`, `sectionAnnuaire(page, titre)` (#3450).',
	}),
);
