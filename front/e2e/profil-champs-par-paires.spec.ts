/*
 *  **Les champs du profil vont par paires sur grand écran** (20/12/2026, demandé
 *  à l'écran sur un Mac) : prénom et nom, e-mail et téléphone, société et
 *  fonction, chacune sur sa ligne. Un champ court étiré sur toute la carte
 *  éloignait sa valeur de son libellé, et l'étage d'un logement se lisait à
 *  l'autre bout de la ligne.
 *
 *  Ce que le test tient, par la géométrie rendue et non par les classes :
 *    - au bureau, les deux champs d'une paire partagent leur ligne, et la paire
 *      société / fonction ouvre la sienne au lieu de combler la place laissée à
 *      côté de l'étage ;
 *    - changer d'adresse fait paraître le mot de passe SOUS l'adresse, dans sa
 *      colonne : le téléphone ne bouge pas ;
 *    - sur téléphone, tout s'empile (`.form-grid-2`, `normes.css`), et le champ
 *      d'étage garde sa cible de 44 px au doigt (#839) — à la souris, il a la
 *      hauteur de ses voisins.
 *
 *  Et ce que l'extraction de la carte dans `InformationsPersonnelles` ne devait
 *  pas perdre : « Enregistrer » envoie l'identité, l'étage SAISI du logement (même
 *  après un changement de photo) et, pour une autre adresse, le mot de passe —
 *  vidé ensuite.
 */
import type { Locator, Page, Request } from '@playwright/test';
import { attendreHydratation, boiteStable, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreCibleTactile } from './cible-tactile';
import { lot } from './lot-donnees';

const LOGEMENT = lot({
	id: 3,
	numero: '15',
	batiment_nom: 'Bât. 4',
	batiment_situation: 'Bât. 4',
	etage: 2,
});

/**  Ouvre le profil ; rend la liste des écritures (méthode, chemin, corps). */
async function ouvrirProfil(page: Page) {
	const ecritures: { methode: string; chemin: string; corps: unknown }[] = [];
	page.on('request', (r: Request) => {
		const chemin = new URL(r.url()).pathname;
		if (chemin.startsWith('/api/') && r.method() !== 'GET') {
			//  Un envoi de fichier part en `multipart` : il n'a pas de corps JSON.
			let corps: unknown;
			try {
				corps = r.postDataJSON();
			} catch {
				corps = null;
			}
			ecritures.push({ methode: r.method(), chemin, corps });
		}
	});
	await simulerApi(page, (chemin) => {
		if (chemin === '/api/auth/me') return MEMBRE_CS;
		if (chemin === '/api/lots/mes-lots') return [LOGEMENT];
		if (chemin === '/api/lots/3/etage') return { ...LOGEMENT, etage: 5 };
		if (chemin === '/api/uploads/avatar') return { url: '/uploads/avatar-temoin.png' };
	});
	await page.goto('/profil');
	await attendreHydratation(page);
	return ecritures;
}

async function boite(champ: Locator) {
	const b = await boiteStable(champ);
	if (!b) throw new Error('champ non rendu');
	return b;
}

/**  Même ligne : bords hauts égaux à un pixel près, le second à droite du premier. */
async function memeLigne(gauche: Locator, droite: Locator) {
	const [g, d] = [await boite(gauche), await boite(droite)];
	expect(Math.abs(g.y - d.y)).toBeLessThanOrEqual(1);
	expect(d.x).toBeGreaterThan(g.x + g.width - 1);
}

/**  Empilés : le second commence sous le premier, au même bord gauche. */
async function empiles(haut: Locator, bas: Locator) {
	const [h, b] = [await boite(haut), await boite(bas)];
	expect(b.y).toBeGreaterThanOrEqual(h.y + h.height);
	expect(Math.abs(h.x - b.x)).toBeLessThanOrEqual(1);
}

test('au bureau, les champs du profil vont par paires @mise-en-page', async ({
	page,
	isMobile,
}) => {
	test.skip(isMobile, 'la disposition par paires est celle du grand écran');
	await ouvrirProfil(page);

	await memeLigne(page.locator('#p-prenom'), page.locator('#p-nom'));
	await memeLigne(page.locator('#p-email'), page.locator('#p-tel'));
	await memeLigne(page.locator('#p-societe'), page.locator('#p-fonction'));
	//  La paire société / fonction ouvre sa ligne, sous l'étage.
	await empiles(page.locator('#p-email'), page.locator('#p-societe'));
	//  À la souris, l'étage a la hauteur de ses voisins.
	const etage = await boite(page.locator('#p-etage-lot-3'));
	expect(Math.abs(etage.height - (await boite(page.locator('#p-tel'))).height)).toBeLessThanOrEqual(
		1,
	);

	//  Une autre adresse fait paraître le mot de passe sous elle : le téléphone reste.
	const avant = await boite(page.locator('#p-tel'));
	await page.locator('#p-email').fill('autre-adresse@exemple.test');
	await expect(page.locator('#p-email-mdp')).toBeVisible();
	await empiles(page.locator('#p-email'), page.locator('#p-email-mdp'));
	expect(await boite(page.locator('#p-tel'))).toEqual(avant);
});

test('sur téléphone, les champs du profil s’empilent @mise-en-page', async ({
	page,
	isMobile,
	hasTouch,
}) => {
	test.skip(!isMobile, 'l’empilement est celui du petit écran');
	await ouvrirProfil(page);

	await empiles(page.locator('#p-prenom'), page.locator('#p-nom'));
	await empiles(page.locator('#p-email'), page.locator('#p-tel'));
	await empiles(page.locator('#p-societe'), page.locator('#p-fonction'));
	if (hasTouch) attendreCibleTactile(await boite(page.locator('#p-etage-lot-3')), 'l’étage');
});

test('« Enregistrer » envoie l’identité, l’étage saisi et le mot de passe d’une autre adresse', async ({
	page,
}) => {
	const ecritures = await ouvrirProfil(page);

	await page.locator('#p-etage-lot-3').fill('5');
	await page.locator('#p-tel').fill('06 00 00 00 00');
	//  Un changement de photo entre-temps ne ramène pas l'étage à sa valeur servie.
	await page
		.locator('input[type="file"]')
		.first()
		.setInputFiles({
			name: 'portrait.png',
			mimeType: 'image/png',
			buffer: Buffer.from('89504e470d0a1a0a', 'hex'),
		});
	await expect.poll(() => ecritures.some((e) => e.chemin === '/api/uploads/avatar')).toBe(true);
	await expect(page.locator('#p-etage-lot-3')).toHaveValue('5');

	await page.locator('#p-email').fill('autre-adresse@exemple.test');
	await page.locator('#p-email-mdp').fill('mot-de-passe-temoin');
	await page.getByRole('button', { name: 'Enregistrer', exact: true }).first().click();

	await expect
		.poll(() => ecritures.find((e) => e.chemin === '/api/lots/3/etage')?.corps)
		.toEqual({ etage: 5 });
	const profil = ecritures.find(
		(e) => e.chemin === '/api/auth/me' && (e.corps as { prenom?: string })?.prenom !== undefined,
	);
	expect(profil?.corps).toMatchObject({
		telephone: '06 00 00 00 00',
		email: 'autre-adresse@exemple.test',
		mot_de_passe_actuel: 'mot-de-passe-temoin',
	});
	await expect(page.locator('#p-email-mdp')).toHaveCount(0);
});
