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

const GENERE = 'Points forts : délai respecté, travail soigné. Points faibles : retard.\nTrès réactif.';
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

async function lireLesAvis(page: Page) {
	await page.goto('/prestataires');
	await attendreHydratation(page);
	const carte = page.locator('#presta-1');
	await carte.getByText('Ascenseurs Témoin').first().click();
	const badges = carte.locator('.not-avis').getByRole('button');
	await expect(badges).toHaveCount(2);
	await badges.nth(0).click();
	const premier = await carte.locator('.not-commentaire').first().innerText();
	await badges.nth(1).click();
	const second = await carte.locator('.not-commentaire').first().innerText();
	return [premier, second];
}

test('un lecteur anglais lit la phrase générée en anglais, le texte libre tel quel', async ({
	page,
}) => {
	await simulerAnglais(page, MEMBRE_CS, reponses);
	const [premier, second] = await lireLesAvis(page);
	expect(premier).toBe(
		'Strengths: on time, high-quality workmanship. Weaknesses: late.\nTrès réactif.',
	);
	//  Un motif inconnu : ce n'est pas une phrase générée, elle reste telle qu'écrite.
	expect(second).toBe(RESSEMBLE);
});

test('cas zéro : un lecteur français lit l’avis à l’octet', async ({ page }) => {
	await simulerApi(page, reponses);
	const [premier, second] = await lireLesAvis(page);
	expect(premier).toBe(GENERE);
	expect(second).toBe(RESSEMBLE);
});
