/*  L'aperçu de la Diffusion d'un nouveau dossier : le canal e-mail témoin, et le chemin
 *  jusqu'à la boîte « Avant d'envoyer ». */
import type { Page } from '@playwright/test';
import type { ApercuDiffusion } from '../src/lib/api';

/** Un aperçu au seul canal e-mail, un membre du conseil écarté : l'appelant pose ce qui le distingue. */
export const apercuCourriel = (
	canal: Partial<ApercuDiffusion['canaux'][number]>,
): ApercuDiffusion => ({
	canaux: [
		{
			canal: 'email',
			actif: true,
			destinataires: [],
			ecartes: [{ qui: 'Paul MARTIN', motif: 'pas d’adresse renseignée' }],
			sujet: 'Affaire — Fuite',
			corps_html: '<p>Fuite</p>',
			ampute: false,
			avec_photo: false,
			...canal,
		},
	],
	attribues_a_la_creation: [],
});

/** « Nouveau dossier », catégorie Panne retenue. */
export async function commencerUnePanne(page: Page) {
	await page.getByRole('button', { name: /Nouveau dossier/ }).click();
	await page
		.getByText(/Ascenseur, chauffage, éclairage/)
		.first()
		.click();
}

/** Le dossier saisi puis soumis : l'aperçu s'ouvre. */
export async function soumettreUnePanne(page: Page) {
	await commencerUnePanne(page);
	await page.getByLabel(/Titre/).first().fill('Fuite au sous-sol');
	await page
		.getByLabel(/Description/)
		.first()
		.fill('Une fuite sous la colonne.');
	await page
		.getByRole('button', { name: /^Créer|^Enregistrer|^Signaler/ })
		.first()
		.click();
}
