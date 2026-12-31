/*
 *  **Traiter une demande de badge, du stock à la facturation** (#4370).
 *
 *  L'API simulée rend ce que le vrai serveur rend après chaque geste (`test_demandes_badge_*`
 *  tient ses règles) ; ceci tient l'écran : une seule étape ouverte à la fois, ce qui part à
 *  chacune, et rien d'envoyé au syndic avant la relecture.
 */
import type { Page, Request } from '@playwright/test';
import type { DemandeDetail } from '../src/lib/api';
import { attendreHydratation, expect, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';
import { courriel, demandeA, DEMANDE_OUVERTE } from './demandes-acces';

/** Ouvre la demande par son lien ; l'API avance d'une étape à chaque geste. */
async function ouvrirLaDemande(page: Page, depart: DemandeDetail) {
	let demande = depart;
	const gestes: Request[] = [];
	const suites: Record<string, () => DemandeDetail> = {
		ancien: () => demandeA(1, { anciens: [DEMANDE_OUVERTE.badges[0]] }),
		codes: () => demandeA(2, { codes: ['V-2102'] }),
		affectation: () => demandeA(3, { codes: ['V-2102'], peut_refuser: false }),
		site: () => demandeA(4, { codes: ['V-2102'], peut_refuser: false }),
		remise: () => demandeA(5, { codes: ['V-2102'], peut_refuser: false }),
		facturation: () =>
			demandeA(6, {
				codes: ['V-2102'],
				peut_refuser: false,
				statut: 'acceptee',
				montant_centimes: 1200,
			}),
		refus: () => ({ ...demande, etape: null, statut: 'refusee', peut_refuser: false }),
		commentaire: () => ({ ...demande, commentaire_cs: 'Syndic relancé.' }),
	};
	page.on('request', (r) => {
		if (r.url().includes('/api/acces/demandes/5/') && r.method() !== 'GET') gestes.push(r);
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/acces/demandes') return [demande];
		if (chemin === '/api/acces/demandes/5') return demande;
		if (chemin.endsWith('/facturation/apercu'))
			return courriel('Facturation : Vigik', ['syndic@exemple.test']);
		if (chemin.endsWith('/recap/apercu'))
			return courriel('Votre badge est remis', ['anne@exemple.test']);
		const suite = /^\/api\/acces\/demandes\/5\/(\w+)$/.exec(chemin)?.[1];
		if (!suite) return undefined;
		return (demande = suites[suite]());
	});
	await page.goto('/espace-cs/badges#demande-acces-5');
	await attendreHydratation(page);
	const carte = page.locator('#demande-acces-5');
	await expect(carte.getByRole('heading', { name: 'Prendre dans le stock' })).toBeVisible();
	const dernier = async (suite: string) => {
		await expect.poll(() => gestes.at(-1)?.url() ?? '').toContain(`/${suite}`);
		return gestes.at(-1)!.postDataJSON();
	};
	return { carte, gestes, dernier };
}

test('les six étapes s’enchaînent ; le syndic ne reçoit rien avant la relecture @mise-en-page', async ({
	page,
}) => {
	const { carte, gestes, dernier } = await ouvrirLaDemande(page, DEMANDE_OUVERTE);
	await expect(carte).toContainText('Là le soir.');
	await expect(carte.getByRole('button', { name: /^Déjà enregistrés/ })).toHaveAttribute(
		'aria-expanded',
		'true',
	);
	await expect(carte).toContainText('V-1001');

	//  1. L'ancien badge : rien ne part avant ses DEUX désactivations, ici et sur le lecteur.
	const ancien = carte.getByRole('button', { name: 'L’ancien est désactivé' });
	await expect(ancien).toBeDisabled();
	await carte.getByLabel(/Désactivé sur le lecteur/).check();
	await expect(ancien).toBeDisabled();
	await carte.getByLabel(/Le marquer « Perdu »/).check();
	await ancien.click();
	expect(await dernier('ancien')).toEqual({ objet_ids: [31], desactive: true });

	//  2. Le stock propose le plus ancien ; un autre code se choisit.
	await expect(carte.getByRole('button', { name: 'Prendre V-2101' })).toBeVisible();
	await carte.getByRole('button', { name: 'V-2102', exact: true }).click();
	await carte.getByRole('button', { name: 'Prendre V-2102' }).click();
	expect(await dernier('codes')).toEqual({ codes: ['V-2102'] });

	//  3 et 4.
	await expect(carte).toContainText('Bâtiment 2');
	await carte.getByRole('button', { name: 'Affecter à ce lot' }).click();
	await dernier('affectation');
	await carte.getByRole('button', { name: 'Le Vigik est programmé' }).click();
	await dernier('site');
	//  Un badge affecté ne se refuse plus.
	await expect(carte.getByRole('button', { name: 'Refuser la demande' })).toHaveCount(0);

	//  5. La remise : par qui, quand, où — la boîte aux lettres du demandeur d'office.
	await carte.getByRole('button', { name: 'Valider la remise' }).click();
	expect(await dernier('remise')).toMatchObject({ remis_par_id: 1, lieu: 'bal_demandeur' });
	await attendreSansDefilementHorizontal(page);

	//  6. La facturation : le prix réglé est proposé, les deux courriels se relisent.
	await expect(carte.getByRole('spinbutton')).toHaveValue('12');
	await carte.getByRole('button', { name: 'Relire et envoyer au syndic' }).click();
	const fenetre = page.getByRole('dialog');
	await expect(fenetre).toContainText('syndic@exemple.test');
	await expect(fenetre).toContainText('anne@exemple.test');
	expect(gestes.some((r) => r.url().endsWith('/facturation'))).toBe(false);
	await fenetre.getByRole('button', { name: 'Confirmer et envoyer' }).click();
	expect(await dernier('facturation')).toEqual({ montant_centimes: 1200, sans_envoi: false });
	await expect(carte).toContainText('Demande terminée.');
});

test('deux badges perdus se désactivent ensemble, pas un troisième', async ({ page }) => {
	const [premier] = DEMANDE_OUVERTE.remplacables;
	const { carte, dernier } = await ouvrirLaDemande(page, {
		...DEMANDE_OUVERTE,
		quantite: 2,
		remplacables: [31, 32, 33].map((id) => ({ ...premier, id, code: `V-10${id}` })),
	});
	const valider = carte.getByRole('button', { name: 'Les anciens sont désactivés' });
	await carte.getByLabel(/Désactivé sur le lecteur/).check();
	await expect(valider).toBeDisabled(); // lesquels ?
	await carte.getByRole('checkbox', { name: /^V-1031/ }).check();
	await carte.getByRole('checkbox', { name: /^V-1032/ }).check();
	await expect(carte.getByRole('checkbox', { name: /^V-1033/ })).toBeDisabled();
	await carte.getByLabel(/Les marquer « Perdu »/).check();
	await valider.click();
	expect(await dernier('ancien')).toEqual({ objet_ids: [31, 32], desactive: true });
});

test('le site des télécommandes s’ouvre depuis l’étape, dans un autre onglet', async ({ page }) => {
	const site = { site: 'Intratone', site_url: 'https://exemple.test/fr' };
	const { carte } = await ouvrirLaDemande(page, {
		...DEMANDE_OUVERTE,
		...site,
		type: 'telecommande',
	});
	//  Dès l'ancien badge : c'est là aussi qu'il se désactive.
	const lien = carte.getByRole('link', { name: 'Ouvrir Intratone' });
	await expect(lien).toHaveAttribute('href', site.site_url);
	await expect(lien).toHaveAttribute('target', '_blank');
	await expect(lien).toHaveAttribute('rel', /noopener/);
});

test('stock vide : la demande attend, et rien ne se prend', async ({ page }) => {
	const { carte } = await ouvrirLaDemande(
		page,
		demandeA(1, { disponibles: [], en_attente_de_stock: true }),
	);
	await expect(carte).toContainText('En attente de stock');
	await expect(carte.getByRole('button', { name: 'Choisir un code' })).toBeDisabled();
	await expect(
		carte.getByRole('button', { name: 'J’ai reçu des Vigik, les ajouter' }),
	).toBeVisible();
	//  Un code arrivé hors du stock débloque la demande.
	await carte.getByRole('textbox').fill('V-3001');
	await expect(carte.getByRole('button', { name: 'Prendre V-3001' })).toBeEnabled();
});

test('refuser demande confirmation, et le motif part', async ({ page }) => {
	const { carte, gestes, dernier } = await ouvrirLaDemande(page, DEMANDE_OUVERTE);
	await carte.getByRole('button', { name: 'Refuser la demande' }).click();
	expect(gestes).toEqual([]);
	await carte.getByLabel(/^Motif/).fill('Déjà deux badges.');
	await carte.getByRole('button', { name: 'Refuser la demande' }).click();
	expect(await dernier('refus')).toEqual({ motif: 'Déjà deux badges.' });
});

test('le commentaire du conseil se dit lu par lui seul', async ({ page }) => {
	const { carte, dernier } = await ouvrirLaDemande(page, DEMANDE_OUVERTE);
	await carte.getByRole('button', { name: '+ Commentaire du conseil' }).click();
	await expect(carte).toContainText('le demandeur ne le voit pas');
	await carte.getByLabel(/^Commentaire du conseil/).fill('Syndic relancé.');
	await carte.getByRole('button', { name: 'Enregistrer', exact: true }).click();
	expect(await dernier('commentaire')).toEqual({ commentaire: 'Syndic relancé.' });
	await expect(
		carte.getByRole('button', { name: 'Modifier le commentaire du conseil' }),
	).toBeVisible();
});

test('sans compte ni courriel au syndic : elle se termine sans envoi à relire', async ({
	page,
}) => {
	const { carte, dernier } = await ouvrirLaDemande(
		page,
		demandeA(5, {
			sans_compte: true,
			user_id: 0,
			recap_a: [],
			codes: ['V-2102'],
			envoi_impossible: 'Aucune adresse n’est réglée pour le syndic.',
		}),
	);
	await expect(carte).toContainText('le site ne lui envoie rien');
	await carte.getByRole('button', { name: 'Terminer la demande' }).click();
	expect(await dernier('facturation')).toEqual({ montant_centimes: 1200, sans_envoi: true });
	await expect(carte).toContainText('Demande terminée.');
});
