/**
 * **Les emplois hors notion du manuel anglais** (`lint:manuel-anglais`, règle 6, #3376) :
 * un bloc où un mot du glossaire (`api/app/contrat/glossaire.json`) ne désigne pas sa
 * notion, déclaré avec sa raison. Le motif de `catalogue-hors-notion.mjs`, rangé par bloc :
 * le manuel se juge bloc par bloc. Une entrée qui cesse de servir est refusée.
 *
 * `{ '<bloc>': { '<terme français>': '<raison>' } }` — le terme tel que le glossaire
 * l'écrit (`fr`).
 */
export const MANUEL_HORS_NOTION = {
	'#par-profil': {
		résident:
			'« copropriétaire résident » se dit « owner-occupier », la forme du profil (13/12/2026)',
	},
	'#ecrans': {
		ordre: 'la suite des entrées du menu (« order »), pas le champ « Ordre » d’affichage',
	},
	'page:/mon-lot': {
		signaler: 'un badge déclaré perdu (« Report lost ») : la note du glossaire, une autre notion',
	},
	'#affaire': {
		résolution: 'une affaire résolue (« resolved »), pas une résolution d’assemblée générale',
	},
	'#qui-la-lit': {
		ordre: 'l’ordre des sections (« order »), pas le champ « Ordre » d’affichage',
	},
	'#transferer-un-courriel': {
		objet: 'l’objet d’un courriel (« subject »), pas un objet remis au locataire',
	},
	'#affaire-depliee': {
		ordre: 'la suite des étapes d’une carte (« order »), pas le champ « Ordre » d’affichage',
	},
	'#icones': {
		pouvoir: 'le verbe « pouvoir », pas un pouvoir d’assemblée générale',
	},
	'#logiciel-libre': {
		titre: 'la locution « à titre commercial », pas un titre',
	},
};
