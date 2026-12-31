/*
 *  « Qui l'a eu » d'une clé ou d'un matériel (#4436) — sur le VRAI écran, API simulée.
 *
 *  Une ligne par emprunt fini : l'heure de Paris de la prise et du retour, et qui a enregistré
 *  ce retour quand ce n'est pas l'emprunteur. Qu'il ait rendu lui-même est le cas courant : la
 *  ligne ne le dit pas.
 */
import type { Detention } from '../src/lib/api';
import { expect, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { fiche, objet, ouvrir, SORTIE } from './materiel-donnees';

const RENDU: Detention = {
	...SORTIE,
	moi: false,
	nom: 'Camille EXEMPLE',
	pris_le: '2026-12-30T10:05:00Z',
	rendu_le: '2026-12-31T08:12:00Z',
	rendu_par_nom: 'Camille EXEMPLE',
};

const LIGNES: Detention[] = [
	{ ...RENDU, id: 1 },
	{ ...RENDU, id: 2, genre: 'prestataire', nom: 'Vitres Témoin', rendu_par_nom: 'CS TÉMOIN' },
	{ ...RENDU, id: 3, perdu: true, rendu_par_nom: 'CS TÉMOIN' },
	//  Le compte qui l'a enregistré n'existe plus.
	{ ...RENDU, id: 4, rendu_par_nom: null },
	{
		...RENDU,
		id: 5,
		nom: 'Jean-Christophe Martin-Leroy',
		fonction: 'Entreprise de nettoyage des vitres',
		rendu_par_nom: 'Marie-Antoinette DE-LA-TOUR-TÉMOIN',
	},
];

test('l’heure de chaque prise et de chaque retour, et qui l’a enregistré si ce n’est pas l’emprunteur @mise-en-page', async ({
	page,
}) => {
	await ouvrir(page, [objet(1)], {
		ancre: '#objet-1',
		reponses: { '/api/materiel/1/historique': LIGNES },
	});
	await fiche(page, 1)
		.getByRole('button', { name: /^Qui l’a eu/ })
		.click();
	const lignes = fiche(page, 1).locator('.liste-bordee li');
	await expect(lignes).toHaveCount(LIGNES.length);

	//  Entre le jour et l'heure, Chromium écrit « , » et WebKit « à ».
	for (const i of LIGNES.keys())
		await expect(lignes.nth(i)).toContainText(
			/30 déc\. 2026(,| à) 11:05 au 31 déc\. 2026(,| à) 09:12/,
		);
	await expect(lignes.nth(0)).not.toContainText('enregistré');
	await expect(lignes.nth(1)).toContainText('retour enregistré par CS TÉMOIN');
	await expect(lignes.nth(2)).toContainText(/perdu\s·\snoté par CS TÉMOIN/);
	await expect(lignes.nth(2)).not.toContainText('retour');
	await expect(lignes.nth(3)).not.toContainText('enregistré');
	await attendreSansDefilementHorizontal(page, 'historique déplié');
});
