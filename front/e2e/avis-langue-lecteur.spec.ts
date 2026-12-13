/*
 *  **La phrase générée d'un avis se lit dans la langue du lecteur** (#3343, chantier #3291).
 *
 *  Les cases cochées d'un avis composent une phrase ENREGISTRÉE en français
 *  (« Points forts : délai respecté. ») : elle est la clé de la relecture
 *  (`decomposerCommentaire`), et le stockage ne change pas. Au RENDU, la phrase se
 *  découpe, ses préfixes et ses motifs se traduisent, le texte libre reste tel qu'écrit —
 *  la règle `RENDU_COMMENTAIRE` de `#lib/notations`, publiée aux apps avec la forme
 *  (`commentaireAvis`). Ce test tient :
 *
 *  1. un lecteur anglais lit « Strengths: on time. » et le texte libre tel quel ;
 *  2. un commentaire qui ne se décompose pas (texte libre qui ressemble) reste tel quel ;
 *  3. cas zéro : un lecteur français lit l'avis à l'octet.
 */
import type { Page } from '@playwright/test';
import { MEMBRE_CS, attendreHydratation, expect, simulerApi, test } from './aides';
import { simulerAnglais } from './anglais';

const OTIS = {
	id: 1,
	nom: 'Ascenseurs Témoin',
	specialite: 'ascenseur',
	type_prestataire: 'maintenance_depannage',
	actif: true,
	archivee: false,
};

const avis = (id: number, commentaire: string) => ({
	id,
	prestataire_id: 1,
	note: 5,
	etat: 'excellent',
	exercice_annee: 2026,
	exercice_libelle: '2026',
	ticket_id: null,
	ticket_titre: null,
	peut_modifier: false,
	commentaire,
	contrat_id: null,
	auteur_id: null,
	auteur_nom: null,
	cree_le: '2026-11-12T10:00:00',
});

const GENERE =
	'Points forts : délai respecté, travail soigné. Points faibles : retard.\nTrès réactif.';
const RESSEMBLE = 'Points forts : la gentillesse.';
const AVIS = [avis(1, GENERE), avis(2, RESSEMBLE)];

const INTERVENTIONS = [
	{
		annee: 2026,
		libelle: '2026',
		nb_interventions: 0,
		nb_notees: 0,
		compte: { mauvais: 0, neutre: 0, excellent: 2 },
		interventions: [],
		avis_generaux: AVIS,
	},
];

const reponses = (api: string) => {
	if (api === '/api/prestataires') return [OTIS];
	if (api === '/api/prestataires/notations') return AVIS;
	if (api === '/api/prestataires/1/interventions') return INTERVENTIONS;
	if (api === '/api/prestataires/affaires-a-noter') return [];
};

/** Ouvre chacun des deux avis et juge son commentaire — `innerText` garde le saut de ligne. */
async function lireLesAvis(page: Page, attendus: [string, string]) {
	await page.goto('/prestataires');
	await attendreHydratation(page);
	const carte = page.locator('#presta-1');
	await carte.getByText('Ascenseurs Témoin').first().click();
	const badges = carte.locator('.not-avis').getByRole('button');
	await expect(badges).toHaveCount(2);
	const commentaire = carte.locator('.not-commentaire').first();
	for (const [i, attendu] of attendus.entries()) {
		await badges.nth(i).click();
		await expect.poll(() => commentaire.innerText()).toBe(attendu);
	}
}

test('un lecteur anglais lit la phrase générée en anglais, le texte libre tel quel', async ({
	page,
}) => {
	await simulerAnglais(page, MEMBRE_CS, reponses);
	//  Le second : un motif inconnu, ce n'est pas une phrase générée — elle reste telle qu'écrite.
	await lireLesAvis(page, [
		'Strengths: on time, high-quality workmanship. Weaknesses: late.\nTrès réactif.',
		RESSEMBLE,
	]);
});

test('cas zéro : un lecteur français lit l’avis à l’octet', async ({ page }) => {
	await simulerApi(page, reponses);
	await lireLesAvis(page, [GENERE, RESSEMBLE]);
});

/*
 *  L'aperçu « Commentaire généré » du formulaire (#3334, point 3 — décision du 13/12/2026 :
 *  la phrase est un RENDU). L'auteur anglais la lit dans sa langue, mais ce qui PART reste
 *  la phrase française, celle que `decomposerCommentaire` relit : le stockage ne change pas.
 */
async function noterDepuisLaFiche(page: Page) {
	const envoyes: Record<string, unknown>[] = [];
	await page.route('**/api/prestataires/notations', (route) => {
		if (route.request().method() !== 'POST') return route.fallback();
		envoyes.push(route.request().postDataJSON());
		return route.fulfill({
			status: 201,
			contentType: 'application/json',
			body: JSON.stringify(avis(9, 'Points forts : délai respecté.')),
		});
	});
	await page.goto('/prestataires');
	await attendreHydratation(page);
	const carte = page.locator('#presta-1');
	await carte.getByText('Ascenseurs Témoin').first().click();
	return { carte, envoyes };
}

test('l’aperçu de la phrase générée suit la langue de l’auteur, l’envoi reste français', async ({
	page,
}) => {
	await simulerAnglais(page, MEMBRE_CS, reponses);
	const { carte, envoyes } = await noterDepuisLaFiche(page);
	await carte.getByRole('button', { name: '⭐ Rate' }).click();
	await carte.getByRole('button', { name: 'Excellent', exact: true }).click();
	await carte.getByLabel('on time').check();
	const apercu = carte.locator('.genere');
	await expect(apercu).toContainText('Strengths: on time.');
	await expect(apercu.locator('[lang="fr"]')).toHaveCount(0);
	//  Le bouton par sa place, pas par son libellé : le pied commun se traduit à part (#3415).
	await carte.locator('.form-actions .btn-primary').click();
	await expect.poll(() => envoyes.length).toBe(1);
	expect(envoyes[0]).toMatchObject({ commentaire: 'Points forts : délai respecté.' });
});

test('cas zéro : l’auteur français voit l’aperçu tel qu’il part', async ({ page }) => {
	await simulerApi(page, reponses);
	const { carte } = await noterDepuisLaFiche(page);
	await carte.getByRole('button', { name: '⭐ Noter' }).click();
	await carte.getByLabel('délai respecté').check();
	await expect(carte.locator('.genere')).toContainText('Points forts : délai respecté.');
});

/*
 *  « (1 avis) » / « (2 avis) » : un nom que le français n'accorde pas s'accorde en anglais
 *  (#3333, point 3). Le survol du badge de moyenne se lit « 1 review », jamais « 1 reviews »,
 *  par la forme `|singulier` de la clé — et le français ne change pas.
 */
/** Le badge lit la moyenne et le nombre d'avis servis avec le prestataire. */
const noteSur = (nb_notations: number) => (api: string) =>
	api === '/api/prestataires' ? [{ ...OTIS, note_moyenne: 5, nb_notations }] : reponses(api);

async function survolDuBadge(page: Page) {
	await page.goto('/prestataires');
	await attendreHydratation(page);
	return page.locator('#presta-1 .not-badge').first();
}

test('le survol du badge accorde « review » au nombre d’avis, en anglais', async ({ page }) => {
	await simulerAnglais(page, MEMBRE_CS, noteSur(1));
	await expect(await survolDuBadge(page)).toHaveAttribute('title', '5/5 (1 review)');
	await simulerAnglais(page, MEMBRE_CS, noteSur(2));
	await expect(await survolDuBadge(page)).toHaveAttribute('title', '5/5 (2 reviews)');
});

test('cas zéro : le survol du badge reste « (1 avis) » en français', async ({ page }) => {
	await simulerApi(page, noteSur(1));
	await expect(await survolDuBadge(page)).toHaveAttribute('title', '5/5 (1 avis)');
});
