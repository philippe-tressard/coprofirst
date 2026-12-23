// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-diffusion-auteur.mjs` (#3452) : la case « M'envoyer une copie »
 * liée sans être envoyée, ou affichée sans être liée, est refusée — y compris par le
 * second saut (`bind:envoyerAuteur`) ; l'envoi direct, la charge composée par
 * `chargeUtileAffaire` (si elle écrit le champ), les canaux coupés, le relais et le
 * commentaire restent permis ; un relais déclaré disparu est signalé.
 */
import { autotest } from './lib-autotest.mjs';

const RELAIS = ['lib/components/SectionDiffusion.svelte'];
const RELAI = { 'lib/components/SectionDiffusion.svelte': '<CanauxNotification bind:auteur />' };
const VIDE = { lient: [], fautifs: [], orphelins: [], relaisAbsents: [] };

export function autotestDiffusionAuteur(relever) {
	const { cas, fin } = autotest(
		'lint:diffusion-auteur',
		(sources, chargeAffaireEnvoie = true, relais = RELAIS) =>
			relever(Object.entries({ ...RELAI, ...sources }), relais, chargeAffaireEnvoie),
	);
	cas(
		'liée et envoyée : permis',
		{ ...VIDE, lient: ['a.svelte'] },
		{ 'a.svelte': '<SectionDiffusion bind:auteur={copie} />\napi.post({ envoyer_auteur: copie })' },
	);
	cas(
		'liée, jamais envoyée : refusé',
		{ ...VIDE, lient: ['a.svelte'], fautifs: ['a.svelte'] },
		{ 'a.svelte': '<SectionDiffusion bind:auteur={copie} />\napi.post({ titre })' },
	);
	cas(
		'l’envoi seulement en commentaire : refusé',
		{ ...VIDE, lient: ['a.svelte'], fautifs: ['a.svelte'] },
		{ 'a.svelte': '<SectionDiffusion bind:auteur={copie} />\n// envoyer_auteur viendra plus tard' },
	);
	cas(
		'le second saut, lié sans envoi : refusé',
		{ ...VIDE, lient: ['a.svelte'], fautifs: ['a.svelte'] },
		{ 'a.svelte': '<FormulaireAnnonceHall bind:envoyerAuteur={copie} />' },
	);
	cas(
		'la charge composée par chargeUtileAffaire : permis',
		{ ...VIDE, lient: ['a.svelte'] },
		{ 'a.svelte': '<SectionDiffusion bind:auteur={copie} />\nchargeUtileAffaire(etat)' },
	);
	cas(
		'chargeUtileAffaire qui n’écrit plus le champ : refusé',
		{ ...VIDE, lient: ['a.svelte'], fautifs: ['a.svelte'] },
		{ 'a.svelte': '<SectionDiffusion bind:auteur={copie} />\nchargeUtileAffaire(etat)' },
		false,
	);
	cas(
		'la case affichée sans être liée : refusé',
		{ ...VIDE, orphelins: ['a.svelte'] },
		{ 'a.svelte': '<ChampsCommuns avecDiffusion />' },
	);
	cas('les canaux coupés : permis', VIDE, {
		'a.svelte': '<ChampsCommuns avecDiffusion avecCanaux={false} />',
	});
	cas('le groupe seul, sans case de copie : permis', VIDE, {
		'a.svelte': '<CanauxNotification groupeSeul bind:whatsapp />',
	});
	cas(
		'le groupe seul, puis les canaux entiers sans lier la case : refusé',
		{ ...VIDE, orphelins: ['a.svelte'] },
		{ 'a.svelte': '<CanauxNotification groupeSeul bind:whatsapp />\n<CanauxNotification />' },
	);
	cas(
		'un relais déclaré disparu : signalé',
		{ ...VIDE, relaisAbsents: ['lib/components/Ancien.svelte'] },
		{},
		true,
		[...RELAIS, 'lib/components/Ancien.svelte'],
	);
	fin();
}
