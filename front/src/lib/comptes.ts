/**
 * Valider un compte en attente — le geste, et ce qu'il rend compte.
 *
 * ## Pourquoi ce module (12/09/2026, #889)
 *
 * Le geste était écrit **deux fois** : `admin` et `espace-cs`. Les deux appellent
 * `traiterCompte` puis, si l'on coche « Nouvel Arrivant », `accueilArrivant`.
 * Elles avaient déjà divergé, et pas sur un détail :
 *
 * | | `admin` | `espace-cs` |
 * |---|---|---|
 * | lots résolus automatiquement | annoncés | **tus** |
 * | copropriétaire aidé introuvable | averti | **tu** |
 * | aucun lot trouvé pour un copropriétaire | averti | **tu** |
 * | message d'accueil | « (bienvenue, consignes, demandes syndic/CS) » | « Actions d'accueil envoyées » |
 *
 * L'endpoint rend pourtant le même `auto_match` aux deux. Le conseil syndical
 * validait donc des comptes sans jamais savoir qu'un copropriétaire aidé n'avait
 * pas été retrouvé — l'information existait, elle n'était pas lue.
 *
 * 🔴 `standards/02` §4 bis : quand deux implémentations coexistent, on retient
 * **la plus disante**. C'est elle qui est ici, et les deux écrans l'obtiennent.
 */
import {
	admin as adminApi,
	arrivees,
	type AccueilArrivantResultat,
	type Annonce,
	type User,
} from '#lib/api/index.ts';
import { t as traduction } from '#lib/i18n/index.ts';
import { get } from 'svelte/store';
import { messageErreur } from '#lib/erreurs.ts';
import { signalerListePerimee } from '#lib/lots-perimes.ts';

//  🔴 `annonceValidation` et `annonceLocataire` ont QUITTÉ ce module le 05/11/2026
//  (#2522) : la phrase que rend une validation — « 3 lot(s) résolu(s)
//  automatiquement », « ⚠️ Aucun lot trouvé dans l'import » — se compose au serveur
//  (`utils/annonce_compte`), et les deux clients la lisent dans `annonce`. L'app iOS,
//  qui ne recopie aucune règle du site, disait « Compte activé. » et perdait
//  l'avertissement. Les textes sont restés les mêmes, au caractère près.

/**  Ce que la validation lit du compte : son identifiant. */
type CompteAValider = Pick<User, 'id'>;

/** Ce que l'accueil d'un nouvel arrivant déclenche — dit en toutes lettres. */
export const ANNONCE_ACCUEIL =
	"Actions d'accueil envoyées (bienvenue, consignes, demandes syndic/CS).";

export interface ValidationDemandee {
	nouvelArrivant: boolean;
	batiment: string;
	ancienResident: string;
	/** Le message de bienvenue part aussi au groupe : coché d'avance, le conseil confirme (#4342). */
	partagerWhatsapp: boolean;
	/** Les lignes du fichier que le conseil dit être à la société de ce compte (#4130). */
	lignesDeSociete: Set<number>;
	/** Les lots au seul nom de famille que le conseil dit être à cette personne (#4231) ; `null` :
	 *  l'écran ne les a pas montrés, et l'annonce du serveur le dit. */
	lotsDuNom: Set<number> | null;
}

/** La demande à l'ouverture : « Nouvel Arrivant » décoché, le bâtiment du compte repris. */
export const demandeVierge = (batiment = ''): ValidationDemandee => ({
	nouvelArrivant: false,
	batiment,
	ancienResident: '',
	partagerWhatsapp: true,
	lignesDeSociete: new Set(),
	lotsDuNom: null,
});

/**
 * Valide le compte, puis déclenche l'accueil si demandé.
 *
 * Rend les annonces à afficher, dans l'ordre — l'appelant les passe au toast.
 * Lève `ApiError` : c'est l'écran qui sait comment le dire.
 *
 * ⚠️ L'accueil part APRÈS la validation et jamais avant : il écrit au syndic et
 * au conseil syndical au sujet d'un compte qui doit exister.
 */
export async function validerCompte(
	utilisateur: CompteAValider,
	demande: ValidationDemandee,
): Promise<Annonce[]> {
	const reponse = await adminApi
		.traiterCompte(utilisateur.id, {
			action: 'valider',
			...(demande.lotsDuNom && { import_ids: [...demande.lotsDuNom] }),
		})
		.catch((e) => {
			signalerListePerimee(e);
			throw e;
		});
	const annonces: Annonce[] = reponse.annonce ? [reponse.annonce] : [];
	const lignes = [...demande.lignesDeSociete];
	if (lignes.length) annonces.push(await rattacherLaSociete(utilisateur.id, lignes));
	if (demande.nouvelArrivant) {
		const rendu = await adminApi.accueilArrivant(utilisateur.id, {
			batiment: demande.batiment || null,
			ancien_resident: demande.ancienResident || null,
			partager_whatsapp: demande.partagerWhatsapp,
		});
		//  Au geste : la langue est posée (#3300).
		const t = get(traduction);
		annonces.push({ ton: 'success', texte: t(ANNONCE_ACCUEIL) });
		const groupe = annonceDuGroupe(rendu.groupe);
		if (groupe) annonces.push(groupe);
	}
	return annonces;
}

/**  Ce qu'il est advenu du message au groupe : la case cochée n'est pas l'envoi. Rien à dire
 *   quand il n'était pas demandé. */
export function annonceDuGroupe(issue: AccueilArrivantResultat['groupe']): Annonce | null {
	const t = get(traduction);
	if (issue === 'programme')
		return { ton: 'success', texte: t('Le message de bienvenue part vers le groupe.') };
	if (issue === 'deja_envoye')
		return {
			ton: 'info',
			texte: t('Cette personne a déjà eu son message de bienvenue : rien n’est reparti au groupe.'),
		};
	if (issue === 'diffusion_eteinte')
		return {
			ton: 'info',
			texte: t('La diffusion WhatsApp est désactivée : rien n’est parti au groupe.'),
		};
	if (issue === 'sans_annonce')
		return {
			ton: 'info',
			texte: t('L’annonce d’arrivée n’est pas publiée à tous : rien n’est parti au groupe.'),
		};
	return null;
}

/**  Après la validation, jamais avant : le serveur refuse un compte en attente. Un échec ne la
 *   défait pas — il se dit, et le geste reste sur la fiche de la personne. */
async function rattacherLaSociete(id: number, lignes: number[]): Promise<Annonce> {
	const t = get(traduction);
	try {
		await arrivees.confirmerSociete(id, lignes);
		return { ton: 'success', texte: t('Lots de la société rattachés à ce compte.') };
	} catch (e) {
		return {
			ton: 'warning',
			texte: t('Les lots de la société ne sont pas rattachés : {erreur}', {
				erreur: messageErreur(e),
			}),
		};
	}
}

//  🔴 `messageErreur` a été RETIRÉE d'ici le 12/09/2026 : elle existait AUSSI
//  dans `#lib/erreurs`, sous le même nom, et les deux ne disaient pas la même
//  chose.
//
//      ici        e.message ?? 'Erreur'
//      erreurs.ts 401 → « votre session a expiré, rechargez la page »
//                 403 → le message du serveur, ou « vous n'avez pas accès »
//                 réseau → « impossible de joindre le serveur »
//
//  ⚠️ L'ironie est instructive : ce fichier est né en retenant **la version la
//  plus disante** de la validation d'un compte, et il portait la version la
//  moins disante du message d'erreur. Deux écrans — `admin` et `espace-cs` —
//  l'importaient d'ici : un 401 leur affichait le message brut du serveur au
//  lieu de dire quoi faire, alors que #519 avait tranché le contraire.
//
//  Elle vit désormais dans `#lib/erreurs`, et là seulement.

/**
 * **Le formulaire d'un compte, en administration** — vierge ou repris.
 *
 * ## 🔴 Pourquoi ici (15/09/2026)
 *
 * Les **huit mêmes clés** étaient énumérées **deux fois** dans
 * `admin/+page.svelte` : la déclaration et `openEdit()`. Ajouter un champ
 * demandait de le poser aux deux endroits — et un champ manqué à l'un des deux
 * donne un formulaire qui affiche une valeur vide sur un compte qui la porte,
 * puis l'efface à l'enregistrement. **En silence.**
 *
 * C'est le troisième écran de la journée à porter ce défaut, après le
 * calendrier (2 écritures), les contrats (3) et les baux (4).
 */
export interface FormulaireCompte {
	nom: string;
	prenom: string;
	email: string;
	telephone: string;
	societe: string;
	statut: string;
	batiment_id: number | null;
	actif: boolean;
	/** Où la personne habite — `0` est le rez-de-chaussée, jamais une absence. */
	etage: number | null;
	/** Pour un locataire : le nom de son bailleur, tel qu'il l'a saisi (#1155). */
	nom_proprietaire: string;
	/** Le nom que la personne a changé elle-même est le bon (`utils/nom_valide`). */
	nom_confirme: boolean;
}

/**
 * Le formulaire d'un compte — vide, ou rempli depuis un compte existant.
 *
 * ⚠️ `actif` vaut `true` par défaut : un compte qu'on crée est actif, et
 * proposer l'inverse ferait d'un oubli de case une désactivation.
 */
export function formulaireCompte(
	u?: { [K in keyof FormulaireCompte]?: FormulaireCompte[K] | null } | null,
): FormulaireCompte {
	return {
		nom: u?.nom ?? '',
		prenom: u?.prenom ?? '',
		email: u?.email ?? '',
		telephone: u?.telephone ?? '',
		societe: u?.societe ?? '',
		statut: u?.statut ?? '',
		batiment_id: u?.batiment_id ?? null,
		actif: u?.actif ?? true,
		etage: u?.etage ?? null,
		nom_proprietaire: u?.nom_proprietaire ?? '',
		nom_confirme: false,
	};
}

/**
 * Les ÉTIQUETTES d'un compte dans la liste des utilisateurs — Loti, TC, Vigik,
 * Bail —, avec ce que chacune dit dans ses trois états (26/09/2026).
 *
 * L'ÉTAT vient du serveur (`utils/etiquettes_compte`) : lui seul connaît les
 * types de lots du compte. Ici, les mots. Les quatre blocs étaient recopiés
 * dans la page, sans info-bulle : un rouge ne disait pas de quoi il manquait.
 */
export const ETIQUETTES_COMPTE: readonly {
	cle: 'loti' | 'tc' | 'vigik' | 'bail';
	libelle: string;
	ok: string;
	manque: string;
	sansObjet: string;
}[] = [
	{
		cle: 'loti',
		libelle: 'Loti',
		ok: 'Rattaché à au moins un lot',
		manque: 'Aucun lot rattaché',
		sansObjet: '',
	},
	{
		cle: 'tc',
		libelle: 'TC',
		ok: 'Porte une télécommande',
		manque: 'Un parking, mais aucune télécommande',
		sansObjet: 'Sans objet : aucun parking',
	},
	{
		cle: 'vigik',
		libelle: 'Vigik',
		ok: 'Porte un badge Vigik',
		manque: 'Un appartement, mais aucun Vigik',
		sansObjet: 'Sans objet : aucun appartement',
	},
	{
		cle: 'bail',
		libelle: 'Bail',
		ok: 'Un bail enregistré',
		manque: 'Bailleur ou locataire, mais aucun bail enregistré',
		sansObjet: 'Sans objet : ni bailleur, ni locataire',
	},
];

/**
 * L'adresse saisie est-elle une AUTRE adresse que celle du compte (#1549) ?
 *
 * Changer l'adresse d'un compte demande le mot de passe de qui agit, puis la
 * confirmation de la nouvelle par un lien : l'écran ne demande le mot de passe
 * que si c'est bien un changement. La casse et les espaces n'en font pas un —
 * le serveur compare de même (`auth/adresse_compte.normaliser_adresse`), et il
 * reste seul juge : l'écran ne fait que savoir quoi demander.
 */
export function adresseChangee(
	saisie: string | null | undefined,
	actuelle: string | null | undefined,
): boolean {
	return formeAdresse(saisie) !== '' && formeAdresse(saisie) !== formeAdresse(actuelle);
}

/** Minuscules, espaces retirés — rien de plus, comme côté serveur. */
function formeAdresse(adresse: string | null | undefined): string {
	return (adresse ?? '').trim().toLowerCase();
}

/**
 * Ce que l'écran annonce une fois le changement demandé — la nouvelle adresse
 * n'est PAS encore celle du compte, et c'est ce qu'il faut dire.
 *
 * `parUnTiers` : l'administrateur change l'adresse d'un autre compte ; c'est
 * alors le titulaire qui confirmera, pas celui qui lit l'annonce.
 *
 * Appelée au geste (l'enregistrement) : la langue s'y lit à l'instant (`get`, #3300).
 */
export function annonceLienEnvoye(nouvelle: string, parUnTiers = false): string {
	const t = get(traduction);
	const adresse = formeAdresse(nouvelle);
	return parUnTiers
		? t(
				'Un lien de confirmation a été envoyé à {adresse}. L’adresse actuelle reste celle du compte jusqu’à ce que son titulaire clique dessus.',
				{ adresse },
			)
		: t(
				'Un lien de confirmation a été envoyé à {adresse}. Votre adresse actuelle reste celle du compte jusqu’à ce que vous cliquiez dessus.',
				{ adresse },
			);
}
