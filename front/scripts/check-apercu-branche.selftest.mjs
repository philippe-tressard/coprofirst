// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-apercu-branche.mjs` (#3452) : un aperçu de diffusion fourni
 * doit être ouvert à la soumission — le 31/08/2026, un écran qui avait l'air branché a
 * envoyé un courriel sans rien montrer (#498). Chaque cas nomme les écrans fautifs.
 */
import { autotest } from './lib-autotest.mjs';

const PORTEUR = 'lib/components/SectionDiffusion.svelte';
const RELAIS = 'lib/components/ChampsCommuns.svelte';
const SOCLE = {
	[PORTEUR]: 'export function ouvrirSiDiffusion() {} export let demanderApercu = null;',
	[RELAIS]: '<SectionDiffusion {demanderApercu} bind:this={refDiffusion} />',
};
const FOURNIT = '<ChampsCommuns demanderApercu={apercuActu} bind:refDiffusion />';
const OUVRE = 'function soumettre() { if (refDiffusion?.ouvrirSiDiffusion()) return; }';

export function autotestApercuBranche(relever) {
	const { cas, fin } = autotest('lint:apercu', (ecrans, socle = SOCLE) => {
		const { fournissent, fautifs, exceptionsMortes } = relever(
			Object.entries({ ...socle, ...ecrans }),
			PORTEUR,
			RELAIS,
		);
		return { fournissent, fautifs: fautifs.map((f) => f.rel), exceptionsMortes };
	});
	const sain = (fournissent) => ({ fournissent, fautifs: [], exceptionsMortes: [] });
	cas('fourni et ouvert à la soumission : permis', sain(['routes/actus.svelte']), {
		'routes/actus.svelte': `${FOURNIT}\n${OUVRE}`,
	});
	cas(
		'fourni sans être ouvert — l’envoi du 31/08 : refusé',
		{ ...sain(['routes/actus.svelte']), fautifs: ['routes/actus.svelte'] },
		{ 'routes/actus.svelte': FOURNIT },
	);
	cas(
		'ouvert seulement dans un commentaire : refusé',
		{ ...sain(['routes/actus.svelte']), fautifs: ['routes/actus.svelte'] },
		{ 'routes/actus.svelte': `${FOURNIT}\n<!-- ${OUVRE} -->` },
	);
	cas(
		'ouvert sans être fourni — la modale vide : refusé',
		{ ...sain([]), fautifs: ['routes/actus.svelte'] },
		{ 'routes/actus.svelte': OUVRE },
	);
	cas(
		'fourni à un composant qui intercepte lui-même : permis',
		sain(['lib/EvolForm.svelte', 'lib/CarteTicket.svelte']),
		{
			'lib/EvolForm.svelte': `<SectionDiffusion demanderApercu={demanderApercu} />\n${OUVRE}`,
			'lib/CarteTicket.svelte': '<EvolForm demanderApercu={apercu} />',
		},
	);
	cas(
		'fourni à un composant qui n’intercepte pas : refusé',
		{ ...sain(['lib/CarteTicket.svelte']), fautifs: ['lib/CarteTicket.svelte'] },
		{
			'lib/EvolForm.svelte': 'export let demanderApercu;',
			'lib/CarteTicket.svelte': '<EvolForm demanderApercu={apercu} />',
		},
	);
	cas(
		'un composant qui intercepte ne se relaie pas à lui-même',
		{ ...sain(['lib/EvolForm.svelte', 'lib/Autre.svelte']), fautifs: ['lib/EvolForm.svelte'] },
		{
			'lib/EvolForm.svelte': '<EvolForm demanderApercu={apercu} />',
			'lib/Autre.svelte': `${FOURNIT}\n${OUVRE}\n<EvolForm />`,
		},
	);
	const INTERCEPTEUR = `<SectionDiffusion demanderApercu={demanderApercu} />\n${OUVRE}`;
	cas(
		'un nom de balise voisin, plus long, ne relaie pas : refusé',
		{
			...sain(['lib/EvolForm.svelte', 'lib/CarteTicket.svelte']),
			fautifs: ['lib/CarteTicket.svelte'],
		},
		{
			'lib/EvolForm.svelte': INTERCEPTEUR,
			'lib/CarteTicket.svelte':
				"import EvolForm from './EvolForm.svelte';\n<EvolFormulaire demanderApercu={apercu} />",
		},
	);
	cas(
		'un homonyme qui intercepte ailleurs ne relaie pas : refusé',
		{
			...sain(['lib/a/Formulaire.svelte', 'lib/b/Formulaire.svelte']),
			fautifs: ['lib/b/Formulaire.svelte'],
		},
		{
			'lib/a/Formulaire.svelte': INTERCEPTEUR,
			'lib/b/Formulaire.svelte': '<Formulaire demanderApercu={apercu} />',
		},
	);
	cas(
		'le porteur et le relais ne s’accusent pas : écartés',
		sain([]),
		{},
		{ [PORTEUR]: `${OUVRE}`, [RELAIS]: FOURNIT },
	);
	cas(
		'un relais déclaré disparu : signalé',
		{ ...sain([]), exceptionsMortes: [RELAIS] },
		{},
		{ [PORTEUR]: SOCLE[PORTEUR] },
	);
	fin();
}
