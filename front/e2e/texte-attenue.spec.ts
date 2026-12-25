/*
 *  **Un état qui s'efface reste lisible** (#4040, suite de #4036).
 *
 *  Une notification lue, un compte inactif, une ligne d'import réglée, un périmètre
 *  désactivé, un diagnostic non applicable et le geste « signaler » s'effaçaient par
 *  `opacity` : le voile retire du contraste à CHAQUE texte de l'élément, badges
 *  compris. Ces éléments portent des gestes actifs (supprimer, réactiver, déplier) :
 *  l'exemption de l'AA pour un contrôle désactivé ne les couvre pas.
 *
 *  Chaque cas affirme d'abord que l'élément est RENDU dans son état atténué — les
 *  relevés d'écran ordinaires étaient verts faute d'en servir un —, puis la marque
 *  qui le dit sans la couleur (un mot, un point absent), puis mesure ses textes.
 */
import type { Page } from '@playwright/test';
import type { LigneImportTelecommandeBrute, LigneImportAcces } from '../src/lib/api/acces';
import type { DiagnosticType, LigneImportLot, StatsImportLots } from '../src/lib/api/patrimoine';
import type { Perimetre } from '../src/lib/perimetres';
import { attendreHydratation, expect, MEMBRE_CS, simulerApi, test } from './aides';
import { attendreLisible, forcerTheme } from './contraste-ecran';
import { nomServi } from './noms-servis';
import { noeud } from './perimetres-temoins';

const ADMIN = { ...MEMBRE_CS, role: 'admin', roles: ['admin'] };

const compte = (id: number, prenom: string, nom: string, extra: Record<string, unknown>) => ({
	id,
	prenom,
	nom,
	nom_affiche: nomServi({ prenom, nom }),
	email: `${prenom.toLowerCase()}@exemple.test`,
	statut: 'copropriétaire_résident',
	role: 'résident',
	roles: ['résident'],
	actif: true,
	batiment_id: null,
	...extra,
});

const ligneLot = (id: number, statut: LigneImportLot['statut']): LigneImportLot => ({
	id,
	batiment_id: 1,
	batiment_nom: 'Bâtiment 1',
	numero: String(100 + id),
	type_raw: 'AP',
	etage_raw: '2',
	no_coproprietaire: '12',
	nom_coproprietaire: 'MARTIN Jeanne',
	statut,
	lot_id: null,
	lot_label: null,
	utilisateurs: ['propriétaire', 'locataire'].map((type_lien, i) => ({
		user_id: i ? null : 21,
		type_lien,
		utilisateur: i
			? null
			: {
					id: 21,
					prenom: 'Jeanne',
					nom: 'Martin',
					nom_affiche: nomServi({ prenom: 'Jeanne', nom: 'Martin' }),
				},
	})),
	notes_admin: null,
	importe_le: '2026-11-01T09:00:00',
	resolu_le: null,
});

const STATS_LOTS: StatsImportLots = {
	total: 2,
	en_attente: 0,
	utilisateur_lie: 0,
	lot_lie: 0,
	resolu: 1,
	ignore: 1,
	avec_user: 2,
};

const ligneBadge = (
	id: number,
	statut: LigneImportTelecommandeBrute['statut'],
	lot: string | null,
): LigneImportAcces<LigneImportTelecommandeBrute> => ({
	id,
	statut,
	user_proprietaire_id: null,
	user_locataire_id: null,
	lot_id: lot ? 5 : null,
	chez_locataire: true,
	refuse_par_locataire: false,
	notes_admin: null,
	importe_le: '2026-11-01T09:00:00',
	resolu_le: null,
	nom_proprietaire: 'MARTIN Jeanne',
	nom_locataire: 'DURAND Paul',
	reference: `TC-${id}`,
	telecommande_id: null,
	proprietaire: null,
	locataire: null,
	lot_label: lot,
	lot_porteurs: lot ? 1 : null,
	rattachable: false,
});

const ARBRE: Perimetre[] = [
	noeud({ id: 1, code: 'jardin', libelle: 'Jardin', ordre: 1 }),
	noeud({
		id: 2,
		code: 'local-velos',
		libelle: 'Local vélos',
		ordre: 2,
		actif: false,
		concerne_tous: true,
		utilise: true,
	}),
];

const diagnostic = (id: number, nom: string, non_applicable: boolean): DiagnosticType => ({
	id,
	code: `diag-${id}`,
	nom,
	texte_legislatif: 'article R1334-14 du code de la santé publique.',
	frequence: '10 ans',
	ordre: id,
	non_applicable,
	rapports: [],
});

const ANNONCE = {
	id: 3,
	titre: 'Vélo enfant',
	description: 'Bon état',
	type_annonce: 'don',
	statut: 'en_cours',
	categorie: 'divers',
	prix: null,
	negotiable: false,
	photos: [],
	auteur_id: 9,
	auteur_prenom: 'Jeanne',
	auteur_nom: 'MARTIN',
	auteur_affiche: 'Jeanne MARTIN',
	gratuit: true,
	auteur_email: null,
	est_auteur: false,
	archivee: false,
	perimetre_cible: [],
	public_cible: [],
	cree_le: '2026-09-26T10:00:00',
};

const notif = (id: number, lue: boolean) => ({
	id,
	type: 'system',
	titre: `Avis ${id}`,
	corps: 'Le compteur se relève <a href="/tickets">mardi</a>.',
	lien: null,
	lue,
	urgente: true,
	cree_le: '2026-11-01T09:00:00',
});

type Cas = {
	quoi: string;
	adresse: string;
	api: Record<string, unknown>;
	/** L'élément atténué : un sélecteur CSS qui n'en désigne qu'un. */
	portee: string;
	/** La marque qui dit l'état sans la couleur. */
	marque: (page: Page) => Promise<void>;
	/** Le geste qui fait paraître l'élément, s'il en faut un. */
	ouvrir?: (page: Page) => Promise<void>;
};

const dit = (portee: string, mot: string | RegExp) => (page: Page) =>
	expect(page.locator(portee)).toContainText(mot);

const CAS: Cas[] = [
	{
		quoi: 'une notification lue',
		adresse: '/notifications',
		api: { '/api/notifications': [notif(1, false), notif(2, true)] },
		portee: '.notif-row.notif-read',
		//  Le point et « Marquer lu » ne sont que sur la non lue.
		marque: async (page) => {
			await expect(page.locator('.notif-unread .unread-dot')).toHaveCount(1);
			await expect(page.locator('.notif-read .unread-dot')).toHaveCount(0);
			await expect(page.locator('.notif-read').getByText('Marquer lu')).toHaveCount(0);
		},
	},
	{
		quoi: 'un compte inactif',
		adresse: '/admin?onglet=utilisateurs',
		api: {
			'/api/admin/utilisateurs': [
				compte(21, 'Jeanne', 'Martin', {}),
				compte(22, 'Paul', 'Durand', { actif: false, statut: 'locataire' }),
			],
		},
		portee: 'tr.row-inactive',
		marque: dit('tr.row-inactive', 'En attente'),
	},
	{
		quoi: 'un compte inactif du conseil syndical',
		adresse: '/admin?onglet=utilisateurs',
		api: {
			'/api/admin/utilisateurs': [
				compte(22, 'Paul', 'Durand', {
					actif: false,
					email_verifie: false,
					roles: ['conseil_syndical'],
				}),
			],
		},
		portee: 'tr.row-inactive',
		marque: dit('tr.row-inactive', 'Email non vérifié'),
	},
	...(
		[
			['resolu', 'résolue', /Résolu|Rattaché/],
			['ignore', 'ignorée', /Ignoré/],
		] as const
	).flatMap(([statut, etat, mot]): Cas[] => [
		{
			quoi: `une ligne d’import de lots ${etat}`,
			adresse: '/admin?onglet=imports&source=lots',
			api: {
				'/api/lots/admin/imports/stats': STATS_LOTS,
				'/api/lots/admin/imports': [ligneLot(1, statut)],
			},
			portee: `tr.imp-row-${statut}`,
			marque: dit(`tr.imp-row-${statut}`, mot),
		},
		{
			quoi: `une ligne d’import de télécommandes ${etat}`,
			adresse: '/admin?onglet=imports&source=telecommandes',
			api: {
				'/api/acces/admin/imports': [
					ligneBadge(1, statut, statut === 'resolu' ? 'Bât. 1 · 101' : null),
				],
			},
			portee: `tr.imp-row-${statut}`,
			marque: dit(`tr.imp-row-${statut}`, mot),
		},
	]),
	{
		quoi: 'un périmètre désactivé',
		adresse: '/admin?onglet=perimetres',
		api: { '/api/perimetres': ARBRE },
		portee: '.ref-item.inactif',
		marque: dit('.ref-item.inactif', 'désactivé'),
	},
	{
		quoi: 'un diagnostic non applicable',
		adresse: '/residence',
		api: {
			'/api/copropriete': { id: 1, nom: 'Résidence témoin' },
			'/api/diagnostics/types': [diagnostic(7, 'Amiante', false), diagnostic(8, 'Plomb', true)],
		},
		portee: '.diag-card-disabled',
		ouvrir: (page) => page.getByText('Diagnostics non applicables (1)').click(),
		marque: dit('.diag-card-disabled', 'Réactiver'),
	},
	{
		quoi: 'le geste « signaler » d’une annonce',
		adresse: '/annonces',
		api: { '/api/annonces': [ANNONCE] },
		portee: '.annonce-signaler',
		ouvrir: (page) => page.locator('.carte-liste', { hasText: 'Vélo enfant' }).click(),
		marque: dit('.annonce-signaler', /Signaler l.annonce/),
	},
];

for (const cas of CAS)
	for (const theme of ['clair', 'sombre'] as const)
		test(`@${theme} — ${cas.quoi} se lit`, async ({ page }) => {
			await simulerApi(page, (chemin) => (chemin === '/api/auth/me' ? ADMIN : cas.api[chemin]));
			await page.goto(cas.adresse);
			await attendreHydratation(page);
			await cas.ouvrir?.(page);
			//  Cas zéro : l'état atténué est bien rendu, une seule fois.
			await expect(page.locator(cas.portee)).toHaveCount(1);
			await expect(page.locator(cas.portee)).toBeVisible();
			await cas.marque(page);
			await forcerTheme(page, theme);
			await attendreLisible(page, cas.portee);
		});
