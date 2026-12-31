/*
 *  **Chercher dans la FAQ, les Courriels dossiers et l'historique des envois (#4428).**
 *
 *  Trois listes se lisaient sans pouvoir y chercher. La FAQ filtre ce qu'elle a reçu,
 *  réponses repliées comprises ; les deux autres n'ont que leurs dernières lignes et
 *  interrogent le serveur — ce qu'on vérifie est donc la requête qui PART, et que la
 *  réponse à une demande dépassée n'écrase pas la dernière.
 */
import type { Page } from '@playwright/test';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreSansDefilementHorizontal } from './defilement';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

const question = (id: number, categorie: string, texte: string, reponse: string) => ({
	id,
	categorie,
	categorie_libelle: categorie,
	question: texte,
	reponse,
	ordre: id,
	actif: true,
});

const FAQ = [
	question(1, 'Accès', 'Comment entrer ?', '<p>Avec un <strong>badge</strong> Vigik.</p>'),
	question(2, 'Déchets', 'Où poser les encombrants ?', '<p>Au local, le mardi.</p>'),
];

async function ouvrirFaq(page: Page, rediger = false) {
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/faq' || chemin === '/api/faq/all') return FAQ;
		if (chemin === '/api/faq/gestes') return { peut_rediger: rediger };
		return undefined;
	});
	await page.goto('/faq');
	await attendreHydratation(page);
}

test('FAQ : la recherche lit la réponse repliée, sans accents, jamais ses balises @mise-en-page', async ({
	page,
}) => {
	await ouvrirFaq(page);
	const champ = page.getByRole('searchbox', { name: 'Recherche' });
	const cartes = page.locator('.carte-liste');
	await expect(cartes).toHaveCount(2);

	await champ.fill('VIGIK badge');
	await expect(cartes).toHaveCount(1);
	await expect(page.locator('#faq-1')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Déchets' })).toHaveCount(0);
	await expect(page.getByText('1 question trouvée')).toBeVisible();
	await attendreSansDefilementHorizontal(page, 'dans la FAQ cherchée');

	await champ.fill('dechets');
	await expect(page.locator('#faq-2')).toBeVisible();
	await expect(cartes).toHaveCount(1);

	await champ.fill('strong');
	await expect(cartes).toHaveCount(0);
	await expect(page.getByText('Aucune question ne correspond.')).toBeVisible();
	await page.getByRole('button', { name: 'Effacer la recherche' }).click();
	await expect(cartes).toHaveCount(2);
});

test('FAQ : créer une question vide la recherche, réorganiser la masque', async ({ page }) => {
	await ouvrirFaq(page, true);
	const champ = page.getByRole('searchbox', { name: 'Recherche' });
	await champ.fill('badge');
	await page.getByRole('button', { name: /Nouvelle question/ }).click();
	await expect(champ).toHaveValue('');
	await page.getByRole('button', { name: 'Réorganiser' }).click();
	await expect(champ).toHaveCount(0);
});

const courriel = (id: number, objet: string, decision: string) => ({
	id,
	releve_le: `2026-12-2${id}T10:00:00`,
	envoye_le: null,
	expediteur: 'Gestionnaire',
	objet,
	decision,
	motif: 'essai',
	ticket_id: null,
	affaire: null,
	a_classer: null,
});

test('Courriels dossiers : le mot et le verdict partent au serveur @mise-en-page', async ({
	page,
}) => {
	const demandes: string[] = [];
	await simulerApi(page, (chemin, adresse) => {
		if (chemin !== '/api/courriels-affaires') return undefined;
		const { searchParams } = new URL(adresse);
		demandes.push(searchParams.toString());
		if (searchParams.get('q') === 'toiture') return { limite: 100, messages: [] };
		if (searchParams.size) return { limite: 1, messages: [courriel(1, 'Portillon', 'refuse')] };
		return {
			limite: 20,
			messages: [courriel(2, 'Hall', 'accepte'), courriel(1, 'Portillon', 'refuse')],
		};
	});
	await page.goto('/espace-cs/courriels');
	const lignes = page.locator('.jv-ligne');
	await expect(lignes).toHaveCount(2);
	expect(demandes).toEqual(['']);

	await page.getByRole('button', { name: /^Refusé/ }).click();
	await expect(lignes).toHaveCount(1);
	expect(demandes.at(-1)).toBe('verdict=refuse');
	//  La réponse atteint son plafond : l'écran le dit au lieu de passer pour complet.
	await expect(page.getByText('Seuls les 1 plus récents')).toBeVisible();
	await attendreSansDefilementHorizontal(page, 'dans les Courriels dossiers filtrés');

	await page.getByRole('searchbox', { name: 'Recherche' }).fill('toiture');
	await expect(page.getByText('Aucun message ne correspond.')).toBeVisible();
	expect(demandes.at(-1)).toBe('q=toiture&verdict=refuse');
	//  Rafraîchir relit la MÊME demande, pas la liste entière.
	const avant = demandes.length;
	await page.getByRole('button', { name: 'Rafraîchir la liste des courriels' }).click();
	await expect.poll(() => demandes.length).toBe(avant + 1);
	expect(demandes.at(-1)).toBe('q=toiture&verdict=refuse');
});

test('Courriels dossiers : une réponse en retard n’écrase pas la dernière', async ({ page }) => {
	await simulerApi(page);
	let relacher = () => {};
	const retenue = new Promise<void>((ok) => (relacher = ok));
	await page.route(
		(url) => url.pathname === '/api/courriels-affaires',
		async (route) => {
			const verdict = new URL(route.request().url()).searchParams.get('verdict');
			if (verdict === 'refuse') await retenue;
			const objet = { refuse: 'En retard', ignore: 'La dernière' }[verdict ?? ''] ?? 'Hall';
			await route.fulfill({ json: { limite: 20, messages: [courriel(1, objet, 'refuse')] } });
		},
	);
	await page.goto('/espace-cs/courriels');
	await expect(page.locator('.jv-titre')).toHaveText('Hall');
	const partie = page.waitForRequest((r) => r.url().includes('verdict=refuse'));
	await page.getByRole('button', { name: /^Refusé/ }).click();
	await partie;
	await page.getByRole('button', { name: /^Ignoré/ }).click();
	await expect(page.locator('.jv-titre')).toHaveText('La dernière');
	const arrivee = page.waitForResponse((r) => r.url().includes('verdict=refuse'));
	relacher();
	await arrivee;
	await expect(page.locator('.jv-titre')).toHaveText('La dernière');
});

test('Historique des envois : retrouver un destinataire, filtrer les échecs @mise-en-page', async ({
	page,
}) => {
	const demandes: string[] = [];
	const envoi = (id: number, statut: string) => ({
		id,
		code: 'ticket_cree',
		destinataire: `personne${id}@exemple.test`,
		sujet: 'Dossier créé',
		statut,
		erreur: statut === 'erreur' ? 'boîte pleine' : null,
		cree_le: '2026-12-20T10:00:00',
	});
	await simulerApi(page, (chemin, adresse) => {
		if (chemin === '/api/auth/me') return ADMIN;
		if (chemin !== '/api/admin/emails/historique') return undefined;
		const { searchParams } = new URL(adresse);
		demandes.push(searchParams.toString());
		if (searchParams.get('q')) return [];
		return searchParams.get('statut') ? [envoi(2, 'erreur')] : [envoi(1, 'succes')];
	});
	await page.goto('/admin?onglet=emails');
	const lignes = page.locator('.table-historique tbody tr');
	await expect(lignes).toHaveCount(1);

	await page.getByRole('button', { name: /^En échec/ }).click();
	await expect(lignes).toContainText('personne2@exemple.test');
	expect(demandes.at(-1)).toBe('statut=erreur');

	await page.locator('#recherche-envois').fill('camille@exemple.test');
	await expect(page.getByText('Aucun envoi ne correspond')).toBeVisible();
	expect(demandes.at(-1)).toBe('q=camille%40exemple.test&statut=erreur');
	await attendreSansDefilementHorizontal(page, 'dans l’historique des envois');
});
