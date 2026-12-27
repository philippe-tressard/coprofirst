//  Le domaine **Arrivée déclarée** (#4130) : ce qu'une personne dit de son emménagement ou de son
//  achat, à l'inscription ou plus tard, et ce que le conseil en fait — `routers/auth_arrivee.py`,
//  `routers/admin/arrivees.py`. Tout est facultatif, et rien ne se transfère sur ces réponses.
import { api } from './client';

export type NatureBien = 'logement' | 'cave' | 'parking';

/** Ce qui part au serveur. Une réponse absente n'a pas été donnée. */
export interface ArriveeSaisie {
	emmenage: boolean | null;
	achat: boolean | null;
	date_arrivee: string | null;
	ancien_coproprietaire: string | null;
	achat_a_plusieurs: boolean | null;
	nom_interphone: string | null;
	biens: { nature: NatureBien; numero: string | null }[];
	/** Absente : elle ne change pas ; vide : elle s'efface. */
	societe?: string;
}

export interface BienDeclare {
	id: number;
	nature: NatureBien;
	numero: string | null;
	traite: boolean;
}

/** Ce que la personne lit de ses réponses. */
export interface ArriveeDeclaree {
	/** Faux : rien n'a été répondu. */
	renseignee: boolean;
	/** Le conseil a tout traité : il ne reste que les « oui » et les « non ». */
	traitee: boolean;
	emmenage: boolean | null;
	achat: boolean | null;
	date_arrivee: string | null;
	ancien_coproprietaire: string | null;
	/** Un lot est déjà rattaché au compte : ce nom ne se demande plus. */
	ancien_inutile: boolean;
	achat_a_plusieurs: boolean | null;
	nom_interphone: string | null;
	/** La démarche d'arrivée est envoyée : ce nom est dans son dossier et ne se demande plus. */
	interphone_inutile: boolean;
	societe: string | null;
	biens: BienDeclare[];
}

/** Une ligne du fichier des lots proposée au conseil pour un compte, jamais appliquée. */
export interface LigneProposee {
	import_id: number;
	nom_du_fichier: string;
	nom_du_lot: string;
}

/** Une autre personne du même nom de famille ; `identique` : du même prénom aussi. */
export interface PorteurDuNom {
	nom_affiche: string;
	lots: string[];
	identique: boolean;
}

/** Les lots que le nom ne suffit pas à attribuer, et qui d'autre le porte. */
export interface LotsAuNom {
	lignes: LigneProposee[];
	porteurs: PorteurDuNom[];
}

/** Les mêmes réponses, pour le conseil : les lots que chaque numéro désigne en plus. */
export interface ArriveeDuConseil extends ArriveeDeclaree {
	/** L'empreinte des réponses lues : renvoyée en complétant, pour ne pas ranimer ce qu'elle a effacé. */
	version: string;
	biens: (BienDeclare & { lots: { id: number; nom_du_lot: string }[] })[];
	lignes_de_la_societe: LigneProposee[];
}

/** Cette liste n'est qu'un complément de la fiche : sous une autre forme, elle n'est pas lue
 *  (`null`) et la fiche reste. */
const lotsAuNom = (lu: LotsAuNom): LotsAuNom | null =>
	Array.isArray(lu?.lignes) && Array.isArray(lu.porteurs) ? lu : null;

export const arrivees = {
	laMienne: () => api.get<ArriveeDeclaree>('/auth/mon-arrivee'),
	enregistrerLaMienne: (saisie: ArriveeSaisie) =>
		api.put<ArriveeDeclaree>('/auth/mon-arrivee', saisie),
	lire: (id: number) => api.get<ArriveeDuConseil>(`/admin/utilisateurs/${id}/arrivee`),
	completer: (id: number, saisie: ArriveeSaisie & { version: string }) =>
		api.put<ArriveeDuConseil>(`/admin/utilisateurs/${id}/arrivee`, saisie),
	/** Ce bien est réglé ; `null` : toute la déclaration. */
	traiter: (id: number, bienId: number | null) =>
		api.post<ArriveeDuConseil>(`/admin/utilisateurs/${id}/arrivee/traiter`, { bien_id: bienId }),
	/** Les lots que le nom de cette personne ne suffit pas à lui attribuer ; `null` : illisibles. */
	lotsDuNom: async (id: number) =>
		lotsAuNom(await api.get<LotsAuNom>(`/admin/utilisateurs/${id}/lots-du-nom`)),
	/** Ces lots sont bien les siens ; rend ceux qui restent proposés. */
	confirmerLotsDuNom: async (id: number, importIds: number[]) =>
		lotsAuNom(
			await api.post<LotsAuNom>(`/admin/utilisateurs/${id}/lots-du-nom/confirmer`, {
				import_ids: importIds,
			}),
		),
	/** Ces lignes du fichier, au nom de la société déclarée, sont bien les lots de ce compte. */
	confirmerSociete: (id: number, importIds: number[]) =>
		api.post<ArriveeDuConseil>(`/admin/utilisateurs/${id}/societe/confirmer`, {
			import_ids: importIds,
		}),
};
