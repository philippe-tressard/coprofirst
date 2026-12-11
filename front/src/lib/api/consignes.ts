/**
 * Les consignes de la fiche arrivant — éditables par le conseil syndical (#1727).
 *
 * À part d'`administration.ts`, qui frôle le plafond de 500 lignes : le client et
 * son type vivent dans leur module, comme `services.ts`.
 *
 * Du TEXTE, jamais du HTML : `**gras**`, `{syndic}` (le nom du syndic, lu dans
 * le contrat au rendu) et `{site}` (l'adresse du site) sont les seules conventions — la fiche l'échappe
 * (`api/app/utils/consignes_arrivant.py`).
 */
import { api } from './client';

/** Une rubrique de la fiche : son titre, puis son texte. */
export interface ConsigneArrivant {
	titre: string;
	contenu: string;
}

/** Le texte tel que l'écran le MONTRE (#3357) : échappé, son `**gras**` en `<strong>` — la
 *  règle de la fiche, servie (`consignes_arrivant.gras_en_html`) ; à rendre par `safeHtml`. */
export interface RenduConsignes {
	accueil: string;
	/** Le texte de chaque rubrique, dans l'ordre des rubriques. */
	consignes: string[];
}

/** `GET|PUT /admin/consignes-arrivant`. */
export interface ConsignesArrivant {
	consignes: ConsigneArrivant[];
	/** Faux tant que la résidence n'a rien saisi : c'est le gabarit du produit. */
	personnalisees: boolean;
	/** La phrase d'accueil, sous « Bonjour et bienvenue ! » — `{site}` y nomme l'adresse du site. */
	accueil: string;
	rendu: RenduConsignes;
}

/**
 * Où en est l'anglais (#3338) — l'état est SERVI, jamais recalculé ici
 * (`api/app/utils/consignes_anglais.py`) :
 * `modele` le gabarit traduit, servi ; `aucune` rien, le français est servi ;
 * `proposee` à relire, le français est servi ; `validee` servie.
 */
export type EtatConsignesAnglais = 'modele' | 'aucune' | 'proposee' | 'validee';

/** `GET|PUT /admin/consignes-arrivant/anglais`. */
export interface ConsignesAnglais {
	etat: EtatConsignesAnglais;
	/** Le français a changé depuis la traduction enregistrée. */
	perimee: boolean;
	/** Un lecteur anglais lit l'anglais. */
	servie: boolean;
	/** Le français d'aujourd'hui, en regard de chaque rubrique. */
	francais: ConsignesArrivant;
	/** De quoi partir : vide là où le produit n'a rien à proposer. */
	consignes: ConsigneArrivant[];
	accueil: string;
	rendu: RenduConsignes;
}

export const consignesArrivant = {
	lire: () => api.get<ConsignesArrivant>('/admin/consignes-arrivant'),
	enregistrer: (consignes: ConsigneArrivant[], accueil: string) =>
		api.put<ConsignesArrivant>('/admin/consignes-arrivant', { consignes, accueil }),
	lireAnglais: () => api.get<ConsignesAnglais>('/admin/consignes-arrivant/anglais'),
	/** `valider` faux : proposition, jamais servie ; vrai : validée, servie. */
	enregistrerAnglais: (consignes: ConsigneArrivant[], accueil: string, valider: boolean) =>
		api.put<ConsignesAnglais>('/admin/consignes-arrivant/anglais', {
			consignes,
			accueil,
			valider,
		}),
};
