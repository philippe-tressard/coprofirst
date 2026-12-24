//  Le schéma en coupe de la résidence (#3855) — `SchemaCoupe`
//  (`api/app/utils/schema_coupe.py`), servi par `GET /lots/schema-coupe`.
//
//  Le RANGEMENT (bâtiment, étage, niveau, circulation, ordre des portes) se calcule dans
//  l'API : le site et les apps montrent le même schéma, et l'écran ne fait que le rendre.

/** Un lot dans le schéma : de quoi le nommer et le retrouver, ni personne ni tantième. */
export interface CaseLotCoupe {
	id: number;
	/** Le numéro de l'acte. */
	numero: string;
	/** La porte ou la place (« 5 & 6 »), quand elle est connue. */
	numero_usage: string | null;
	/** La nature du règlement, sinon le type (`logement`, `cave`, `parking`…). */
	nature: string;
	/** Cette nature en clair, servie. */
	libelle_nature: string;
	/** Le nom que les résidents emploient ; `nom_du_lot` le porte à la place de la porte. */
	nom_courant: string | null;
	/** « Logement 321 (lot 312) », servi. */
	nom_du_lot: string;
	/** Les photos de la place, au sous-sol (#3856) — conseil et administration. */
	photos: string[];
}

/** Un étage d'un bâtiment, au-dessus du sol. */
export interface NiveauCoupe {
	/** `null` : les lots du bâtiment dont l'étage n'est pas saisi, en dernière rangée. */
	etage: number | null;
	/** « RDC », « 2ème étage », servi ; vide sans étage (l'écran dit « Étage non renseigné »). */
	libelle: string;
	lots: CaseLotCoupe[];
}

export interface BatimentCoupe {
	id: number;
	/** « Bât. 1 (D) », servi. */
	libelle: string;
	/** Du plus haut étage au rez-de-chaussée. */
	niveaux: NiveauCoupe[];
}

/** Les lots d'un niveau du sous-sol que dessert une même circulation. */
export interface GroupeCirculationCoupe {
	/** `null` : les lots sans circulation connue. */
	code: string | null;
	/** Vide sans circulation : l'écran dit « Sans circulation ». */
	libelle: string;
	lots: CaseLotCoupe[];
}

export interface SousSolCoupe {
	etage: number;
	/** « SS 1 », servi. */
	libelle: string;
	circulations: GroupeCirculationCoupe[];
	/** Les photos du niveau entier (#3856). */
	photos: string[];
}

export interface SchemaCoupe {
	batiments: BatimentCoupe[];
	/** Du premier sous-sol au plus profond. */
	sous_sols: SousSolCoupe[];
	/** Sans étage, ou au-dessus du sol sans bâtiment : jamais retirés du schéma. */
	non_situes: CaseLotCoupe[];
}

/** Ce qu'on ajoute ou retire, sur UNE cible : un sous-sol (`etage`) ou une place (`lot_id`). */
export interface RetouchePhotos {
	etage?: number;
	lot_id?: number;
	ajouter?: string[];
	retirer?: string[];
}
