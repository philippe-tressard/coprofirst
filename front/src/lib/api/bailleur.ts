//  La GESTION LOCATIVE : les baux d'un bailleur, l'inventaire de ce qu'il remet,
//  et les accès qu'il confie à son locataire — vus des deux côtés du bail.
//
//  ⚠️ Fragment de `lib/api/` — extrait de `patrimoine.ts` le 04/10/2026 (#1572) :
//  typer ses retours le portait au-delà des 500 lignes, et le bail est une couture
//  existante (`routers/bailleur/`, son propre paquet côté serveur).
//
//  ⚠️ La surface publique NE BOUGE PAS : `index.ts` réexporte tout, et les
//  `from '#lib/api/index.ts'` du front ne changent pas d'une ligne.
import { api } from './client';

/**
 *  Un objet remis au locataire — clé, badge, télécommande. C'est la ligne de
 *  l'inventaire d'un bail.
 *
 *  ⚠️ Le type vit ICI et non dans l'écran qui l'affiche (#806) : c'est une
 *  réponse d'API, et il était déclaré à l'identique dans `mon-lot` et dans le
 *  composant qui rend le tableau.
 */
export interface ObjetRemis {
	id: number;
	bail_id: number;
	type: string;
	libelle: string;
	quantite: number;
	reference: string | null;
	statut: string;
	remis_le: string | null;
	rendu_le: string | null;
	/**  Absente chez le locataire : les notes sont celles du bailleur (#3974). */
	notes?: string | null;
	cree_le: string;
}

/**
 *  Un bail, tel que le rend l'API (`BailOut`, `routers/bailleur/commun.py`).
 *
 *  ⚠️ Il était déclaré dans l'écran `mon-lot` (#1044) pendant que le client
 *  rendait `any` : l'écran retypait ce que le client aurait dû dire, et il en
 *  omettait trois champs du contrat. Même raison qu'`ObjetRemis` juste au-dessus.
 */
export interface Bail {
	id: number;
	lot_id: number;
	/**  Vide : le lot n'a pas de copropriétaire inscrit — le locataire arrivant que
	 *   saisit le conseil (#3778). Seules les routes du conseil en servent. */
	bailleur_id: number | null;
	locataire_id: number | null;
	locataire_nom: string | null;
	locataire_prenom: string | null;
	/** « Prénom NOM » du locataire — celui de son compte s'il en a un (#3778), sinon
	 *  celui saisi ; rendu par le serveur, vide s'il manque (#2633). */
	locataire_nom_affiche: string;
	/** La PERSONNE du locataire, servie (`utils/locataire_du_bail.champs_du_locataire`) :
	 *  les baux de même clé forment un bloc — un compte, ou le même nom complet. */
	locataire_cle: string;
	/**  « Prénom NOM » du bailleur, inscrit ou non ; vide si personne ne le connaît (servi aux
	 *   routes du conseil seulement, #4364). */
	bailleur_nom_affiche?: string | null;
	/**  Le conseil confie et reprend les badges de ce bail : le lot n'a aucun copropriétaire
	 *   inscrit (servi aux routes du conseil seulement, #3934). */
	acces_par_le_conseil?: boolean;
	/**  Le message de bienvenue de cette personne est publié : le geste ne s'offre plus
	 *   (servi aux routes du conseil seulement, #3935). */
	bienvenue_publiee?: boolean;
	/**  Entré depuis deux mois ou plus : le message de bienvenue ne s'offre plus (servi aux
	 *   routes du conseil seulement). */
	arrivee_ancienne?: boolean;
	locataire_email: string | null;
	locataire_telephone: string | null;
	/**  Le jour de la SAISIE quand `date_entree_connue` est faux — `entreeDuBail` le dit. */
	date_entree: string;
	/**  Faux : personne ne connaît la date d'entrée (#3956). */
	date_entree_connue: boolean;
	date_sortie_prevue: string | null;
	date_sortie_reelle: string | null;
	statut: string;
	notes: string | null;
	cree_le: string;
	mis_a_jour_le: string;
	objets: ObjetRemis[];
}

/**
 *  Un Vigik ou une télécommande vu depuis un bail (`AccesOut`,
 *  `routers/bailleur/acces.py`) : où il est, et s'il peut être confié au
 *  locataire. Déclaré dans `ModaleAccesBail` jusqu'au #1044.
 *
 *  ⚠️ Ne pas le confondre avec `AccesAdmin` (`./acces`) : même objet, autre
 *  point de vue — l'inventaire du parc, sans la question du bail.
 */
export interface AccesBail {
	id: number;
	code: string;
	type: 'vigik' | 'telecommande';
	lot_id: number | null;
	lot_type: 'appartement' | 'parking' | 'cave' | string | null;
	/** Le type du lot en clair — « Appartement » (#2507, servi par l'API). */
	lot_libelle_type: string | null;
	lot_label: string | null;
	statut: string;
	chez_locataire: boolean;
	bail_id: number | null;
	eligible_transfert: boolean;
	recommande: boolean;
	motif_non_eligible: string | null;
	cree_le: string;
}

/**  Les badges à montrer sous un bail en cours — `AccesDuBailOut` (#3955). */
export interface AccesDuBail {
	bail_id: number;
	acces: AccesBail[];
}

/**  Une remise ou un retour d'un badge du bail, et son auteur — `RemiseAccesOut` (#3934). */
export interface RemiseAcces {
	type: 'vigik' | 'telecommande';
	code: string;
	geste: 'remis' | 'rendu';
	/**  L'auteur en clair ; `null` pour un retour sans auteur — la fin du bail. */
	auteur: string | null;
	le: string;
}

/**  Les badges d'un bail : les lire, les remettre, les reprendre, en lire l'historique.
 *   Ceux du bailleur (ses badges), ou ceux du conseil (les badges du lot, #3934) : la
 *   modale et le geste « Auto » sont écrits une fois, pour les deux. */
export interface ClientAccesBail {
	/**  Sous chaque bail en cours, les badges de son lot — une lecture pour tous (#3955). */
	parBail: () => Promise<AccesDuBail[]>;
	lire: (bailId: number) => Promise<AccesBail[]>;
	remettre: (bailId: number, data: BadgesChoisis) => Promise<AccesBail[]>;
	rendre: (bailId: number, data?: BadgesChoisis) => Promise<AccesBail[]>;
	historique: (bailId: number) => Promise<RemiseAcces[]>;
}

export interface BadgesChoisis {
	vigik_ids: number[];
	tc_ids: number[];
}

/**  Un compte locataire proposé au bailleur — `LocataireInfo` (`routers/bailleur/baux.py`).
 *
 *   Monté de `RechercheLocataire` (#1044), qui le déclarait sous le nom `Compte`.
 *   🔴 L'adresse arrive MASQUÉE (`p***@domaine.test`, #2153) : entière, elle faisait
 *   de la recherche un annuaire de la résidence pour tout copropriétaire. */
export interface LocataireTrouve {
	id: number;
	nom: string;
	prenom: string;
	/** « Prénom NOM » rendu par le serveur (#2633). */
	nom_affiche: string;
	email_masque: string;
	actif: boolean;
}

/**  Le bail du locataire connecté — `BailLocataireOut` (`routers/bailleur/acces.py`) :
 *   son lot, son bailleur, et les accès qui lui ont été confiés. `null` sans bail. */
export interface BailLocataire {
	id: number;
	lot_id: number;
	lot_numero: string | null;
	/** « Logement 321 (lot 312) » — le nom du lot, comme partout (`nom_du_lot`, #3975). */
	lot_nom: string | null;
	lot_type: string | null;
	lot_type_appartement: string | null;
	/** Le type du lot et sa précision en clair — « Appartement – T3 » (#2507). */
	lot_libelle_type_complet: string | null;
	lot_etage: number | null;
	/** L'étage en clair — « RDC », « 2ème », « SS 1 » ; vide sans étage (#2633). */
	lot_etage_libelle: string;
	/** Le même dans une phrase — « 2ème étage ». */
	lot_etage_libelle_complet: string;
	lot_superficie: number | null;
	lot_batiment_nom: string | null;
	/** Le bâtiment à afficher : celui de l'acte, sinon celui qui dessert le lot (#4022). */
	lot_batiment_situation: string | null;
	bailleur_nom: string;
	bailleur_prenom: string;
	/** « Prénom NOM » du bailleur, rendu par le serveur (#2633). */
	bailleur_nom_affiche: string;
	bailleur_email: string | null;
	bailleur_telephone: string | null;
	date_entree: string;
	/**  Faux : `date_entree` est le jour de la saisie (#3956). */
	date_entree_connue: boolean;
	date_sortie_prevue: string | null;
	/** La valeur de `StatutBail`. */
	statut: string;
	acces: AccesBail[];
}

/**  Un bail du locataire connecté, en cours ou terminé — `LocationOut` (#3974). */
export interface Location extends BailLocataire {
	/**  Le bailleur, servi : les baux de même clé forment une carte. */
	bailleur_cle: string;
	date_sortie_reelle: string | null;
	objets: ObjetRemis[];
}

/**  Un geste fait sur un bail, en clair — `GesteBailOut` (#3974). */
export interface GesteBail {
	texte: string;
	/**  Ce que l'auteur a écrit pour les deux parties — du texte brut (#4055). */
	commentaire?: string | null;
	/**  « Date d'entrée : 01/12/2026 → 15/12/2026 », une par champ touché. */
	precisions: string[];
	/**  `null` : personne ne l'a fait à la main (la fin du bail, un compte supprimé). */
	auteur: string | null;
	le: string;
}

/**  Un bail qui n'existe plus, et son historique — `BailSupprimeOut` (#3974). */
export interface BailSupprime {
	bail_id: number;
	lot_nom: string;
	supprime_le: string;
	historique: GesteBail[];
}

/**  Un lot que ce compte loue, et s'il peut le rendre — `LotARendre` (#4055). */
export interface LotARendre {
	lot_id: number;
	/**  Vide : il le loue sans bail. */
	bail_id: number | null;
	peut_rendre: boolean;
	/**  Pourquoi il ne le peut pas, dans la langue de qui lit. */
	refus: string | null;
}

/**  La valeur de `MotifRetour`. */
export type MotifRetour = 'jamais_remis' | 'rendu';

/**  Un compte rattaché à un lot comme locataire, sans bail — `LocataireSansBail` (#4055). */
export interface LocataireSansBail {
	lot_id: number;
	lot_nom: string;
	locataire_id: number;
	locataire_nom_affiche: string;
}

/**  Ce qui s'est fait sur un lot loué sans bail — `LotSansBailOut` (#4055). */
export interface LotSansBail {
	cle: string;
	lot_id: number;
	lot_nom: string;
	/**  Vide quand c'est le locataire qui lit. */
	locataire: string | null;
	le: string;
	historique: GesteBail[];
}

export const bailleur = {
	mesBaux: () => api.get<Bail[]>('/bailleur/mes-baux'),
	//  🔴 `creerBail` A ÉTÉ RETIRÉE (12/09/2026, #932), avec son endpoint.
	//
	//  `POST /bailleur/lots/{lot_id}/bail` était `creer-multi` **recopié pour un
	//  seul lot** : même garde « ce lot a déjà un bail en cours », même
	//  construction du `LocationBail`, à la boucle près. Deux copies d'un même
	//  invariant divergent — et celle-ci n'avait aucun appelant, masquée dans le
	//  relevé par l'homonyme `creerBailMulti`.
	//
	//  Créer un bail sur un lot, c'est `creerBailMulti({ lot_ids: [id], … })`.
	creerBailMulti: (data: unknown) => api.post<Bail[]>('/bailleur/baux/creer-multi', data),
	//  🔴 `getBail` A ÉTÉ RETIRÉE (#801) : l'écran `mon-lot` tient déjà ses baux
	//  par `mesBaux()` / `bauxDuConseil()` / `monBail()`, et travaille dessus. Relire
	//  un bail seul depuis le serveur donnerait un second exemplaire du même
	//  objet, libre de diverger de celui de la liste affichée.
	updateBail: (id: number, data: unknown) => api.patch<Bail>(`/bailleur/baux/${id}`, data),
	terminerBail: (id: number, data: unknown) =>
		api.post<Bail>(`/bailleur/baux/${id}/terminer`, data),
	annulerSortieBail: (id: number) => api.post<Bail>(`/bailleur/baux/${id}/annuler-sortie`),
	//  ✅ Ces deux méthodes ont porté la déclaration « sans appelant » de #806
	//  pendant quelques heures : rien ne les appelait, et il était donc impossible
	//  d'enregistrer un objet remis dans l'inventaire d'un bail — ni d'en corriger
	//  un. `InventaireBail.svelte` les appelle depuis le 06/09/2026.
	//
	//  ⚠️ La déclaration a été retirée le jour même, et `lint:client-appele` l'a
	//  EXIGÉ : une tolérance qui ne sert plus finit par en couvrir une qui compte.
	//
	//  ⚠️ Le motif n'est pas cité littéralement ci-dessus, et c'est délibéré : le
	//  contrôle lit les commentaires, et une citation le réactiverait. Un
	//  garde-fou qui se déclenche sur le récit de sa propre application est un
	//  faux positif qu'on apprend à ignorer.
	ajouterObjet: (bail_id: number, data: unknown) =>
		api.post<ObjetRemis>(`/bailleur/baux/${bail_id}/objets`, data),
	updateObjet: (bail_id: number, obj_id: number, data: unknown) =>
		api.patch<ObjetRemis>(`/bailleur/baux/${bail_id}/objets/${obj_id}`, data),
	retourObjet: (bail_id: number, obj_id: number, data: unknown) =>
		api.post<ObjetRemis>(`/bailleur/baux/${bail_id}/objets/${obj_id}/retour`, data),
	supprimerObjet: (bail_id: number, obj_id: number) =>
		api.delete(`/bailleur/baux/${bail_id}/objets/${obj_id}`),
	supprimerBail: (bail_id: number) => api.delete(`/bailleur/baux/${bail_id}`),
	//  🔴 `tousBaux` a quitté le site (#3778) : la route des applications
	//  ne sert pas les baux sans bailleur, que les apps publiées ne savent pas
	//  décoder. Le conseil lit `bauxDuConseil`, qui les sert tous.
	bauxDuConseil: () => api.get<Bail[]>('/bailleur/baux-du-conseil'),
	enregistrerArrivant: (data: unknown) => api.post<Bail[]>('/bailleur/arrivants', data),
	corrigerArrivant: (id: number, data: unknown) =>
		api.patch<Bail>(`/bailleur/arrivants/${id}`, data),
	terminerArrivant: (id: number, data: unknown) =>
		api.post<Bail>(`/bailleur/arrivants/${id}/terminer`, data),
	annulerSortieArrivant: (id: number) => api.post<Bail>(`/bailleur/arrivants/${id}/annuler-sortie`),
	/**  Le message de bienvenue, une fois par personne ; `whatsapp` dit s'il part au groupe. */
	publierBienvenue: (id: number, data: { partager_whatsapp: boolean }) =>
		api.post<{ ticket_id: number; whatsapp: boolean }>(`/bailleur/arrivants/${id}/bienvenue`, data),
	// Recherche locataire & gestion accès
	searchLocataire: (q: string) =>
		api.get<LocataireTrouve[]>(`/bailleur/search-locataire?q=${encodeURIComponent(q)}`),
	locatairesSuggeres: () => api.get<LocataireTrouve[]>('/bailleur/locataires-suggeres'),
	accesDesBaux: () => api.get<AccesDuBail[]>('/bailleur/acces-des-baux'),
	accesDesBauxDuConseil: () => api.get<AccesDuBail[]>('/bailleur/acces-des-baux-du-conseil'),
	accesBail: (bail_id: number) => api.get<AccesBail[]>(`/bailleur/baux/${bail_id}/acces`),
	transfererAcces: (bail_id: number, data: BadgesChoisis) =>
		api.post<AccesBail[]>(`/bailleur/baux/${bail_id}/transferer-acces`, data),
	recupererAcces: (bail_id: number, data?: BadgesChoisis) =>
		api.post<AccesBail[]>(`/bailleur/baux/${bail_id}/recuperer-acces`, data ?? {}),
	historiqueAcces: (bail_id: number) =>
		api.get<RemiseAcces[]>(`/bailleur/baux/${bail_id}/acces/historique`),
	//  Les badges du LOT du bail, que le conseil confie tant que le lot n'a aucun
	//  copropriétaire inscrit (#3934).
	accesDuLot: (bail_id: number) => api.get<AccesBail[]>(`/bailleur/arrivants/${bail_id}/acces`),
	remettreAccesDuLot: (bail_id: number, data: BadgesChoisis) =>
		api.post<AccesBail[]>(`/bailleur/arrivants/${bail_id}/remettre-acces`, data),
	rendreAccesDuLot: (bail_id: number, data?: BadgesChoisis) =>
		api.post<AccesBail[]>(`/bailleur/arrivants/${bail_id}/rendre-acces`, data ?? {}),
	historiqueAccesDuLot: (bail_id: number) =>
		api.get<RemiseAcces[]>(`/bailleur/arrivants/${bail_id}/acces/historique`),
	mesAccesRecus: () => api.get<AccesBail[]>('/bailleur/mes-acces-recus'),
	//  `mon-bail` n'en rend qu'un : les apps le lisent, le site lit tous ceux du locataire.
	mesLocations: () => api.get<Location[]>('/bailleur/mes-locations'),
	//  L'historique d'un bail (#3974) : le bailleur, le conseil, le locataire du bail —
	//  chacun sa route, et ce qu'elle lui laisse lire.
	historiqueBail: (bail_id: number) => api.get<GesteBail[]>(`/bailleur/baux/${bail_id}/historique`),
	historiqueArrivant: (bail_id: number) =>
		api.get<GesteBail[]>(`/bailleur/arrivants/${bail_id}/historique`),
	historiqueLocation: (bail_id: number) =>
		api.get<GesteBail[]>(`/bailleur/mes-locations/${bail_id}/historique`),
	bauxSupprimes: () => api.get<BailSupprime[]>('/bailleur/baux-supprimes'),
	bauxSupprimesDuConseil: () => api.get<BailSupprime[]>('/bailleur/baux-supprimes-du-conseil'),
	mesLocationsSupprimees: () => api.get<BailSupprime[]>('/bailleur/mes-locations-supprimees'),
	//  Rendre un lot, le retirer, commenter un bail (#4055).
	mesLotsARendre: () => api.get<LotARendre[]>('/bailleur/mes-lots-a-rendre'),
	rendreLot: (lot_id: number, data: { motif: MotifRetour; commentaire: string | null }) =>
		api.post<void>(`/bailleur/mes-lots-loues/${lot_id}/rendre`, data),
	locatairesSansBail: () => api.get<LocataireSansBail[]>('/bailleur/locataires-sans-bail'),
	retirerLocataire: (lot_id: number, locataire_id: number, commentaire: string | null) =>
		api.post<void>(`/bailleur/lots/${lot_id}/locataires/${locataire_id}/retirer`, { commentaire }),
	commenterBail: (bail_id: number, commentaire: string) =>
		api.post<void>(`/bailleur/baux/${bail_id}/commentaires`, { commentaire }),
	commenterArrivant: (bail_id: number, commentaire: string) =>
		api.post<void>(`/bailleur/arrivants/${bail_id}/commentaires`, { commentaire }),
	commenterLocation: (bail_id: number, commentaire: string) =>
		api.post<void>(`/bailleur/mes-locations/${bail_id}/commentaires`, { commentaire }),
	lotsRendus: () => api.get<LotSansBail[]>('/bailleur/lots-rendus'),
	lotsRendusDuConseil: () => api.get<LotSansBail[]>('/bailleur/lots-rendus-du-conseil'),
	mesLotsRendus: () => api.get<LotSansBail[]>('/bailleur/mes-lots-rendus'),
	//  Ce que le conseil a décidé sur un lot loué sans bail (#4485).
	lotsSansBail: () => api.get<LotSansBail[]>('/bailleur/lots-sans-bail'),
	lotsSansBailDuConseil: () => api.get<LotSansBail[]>('/bailleur/lots-sans-bail-du-conseil'),
	mesLotsSansBail: () => api.get<LotSansBail[]>('/bailleur/mes-lots-sans-bail'),
};
