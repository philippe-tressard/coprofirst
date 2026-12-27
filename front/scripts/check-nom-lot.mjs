/**
 * Garde-fou : un lot se nomme par le nom SERVI, jamais depuis son numéro (#3975).
 *
 * ## Le défaut (23/12/2026)
 *
 * Sept écrans posaient eux-mêmes « Bât. 1 / 490 », « Lot 490 », « N° 490 » ou « Parking -
 * 490 ». Or 490 est le numéro de l'ACTE : la place au sol porte le 50. Un lot se nomme
 * « Parking 50 (lot 490) », et c'est l'API qui compose ce nom (`nom_du_lot`,
 * `api/app/utils/libelles_lot.py`) — le site et les apps le lisent.
 *
 * ## Ce qu'il refuse
 *
 * - `lot.numero`, `selectedLot.numero`… et `x.lot_numero`, partout ;
 * - tout `x.numero` dans un fichier qui manipule un type de lot (`MonLot`, `LotPropose`,
 *   `CaseLotCoupe`) : la variable s'y appelle souvent `l`. N'en sont pas : un bâtiment
 *   (`bat.numero`) et une ligne lue d'un fichier d'import (`imp.numero`).
 *
 * - `lot.batiment_nom`, `l.batiment_nom`, `x.lot_batiment_nom` (#4022) : le bâtiment de l'ACTE,
 *   nul pour un parking. Un lot se situe par `batiment_situation`, servi à côté.
 *
 * Un écran qui a besoin du numéro SEUL (une colonne « Lot », un tri, une recherche, le
 * rapprochement avec un fichier) se déclare ici avec sa raison ; une exception qui ne sert
 * plus fait échouer. Le pendant côté API : `test_nom_du_lot_source_unique.py`.
 *
 * Lancer : node scripts/check-nom-lot.mjs [--selftest]
 */
import { controler, lignesPortant } from './lib-source-unique.mjs';

const NOMME_LOT = /\b\w*[lL]ot\.numero\b|\.lot_numero\b/;
const TYPE_DE_LOT = /\b(?:MonLot|LotPropose|CaseLotCoupe)\b/;

/** Le bâtiment d'un compte (`u.batiment_nom`) ou d'une ligne d'import n'en est pas. */
const BATIMENT_DE_L_ACTE =
	/\b(?:\w*[lL]ot|l|appartements\[0\])\.batiment_nom\b|\.lot_batiment_nom\b/;

const EXCEPTIONS = {
	'src/lib/components/DesignationLot.svelte':
		'Admin › Lots : ses confirmations disent le numéro, le nom et la porte étant ce qu’on y change',
	'src/lib/components/OngletLots.svelte':
		'Admin › Lots : une colonne par numéro (lot, porte ou place), et le tri par lot',
	'src/lib/components/plan-lots/CaseLotPlan.svelte':
		'la case du plan : la porte en grand, le numéro de lot dessous — la place manque pour le nom',
	'src/lib/components/plan-lots/OngletPlanLots.svelte':
		'la recherche du plan, par numéro de lot aussi',
	'src/routes/(app)/mon-lot/+page.svelte':
		'la ligne « Lot » des caractéristiques, sous le nom entier',
};

function fautes(texte) {
	const motif = TYPE_DE_LOT.test(texte)
		? /(?<!\bbat|\bbatiment|\bimp)\.(?:lot_)?numero(?![-\w])/
		: NOMME_LOT;
	return [...lignesPortant(motif)(texte), ...lignesPortant(BATIMENT_DE_L_ACTE)(texte)];
}

const CAS = [
	["<span>{lot.batiment_situation ?? '—'} / {lot.numero}</span>", 1],
	["{$t('Lot {numero}', { numero: selectedLot.numero })}", 1],
	["{bail.lot_numero ?? '—'}", 1],
	['let lots: MonLot[];\nconst nom = (l) => `Lot ${l.numero}`;', 1],
	['let lots: MonLot[];\nconst b = bat.numero;\nconst c = `.numero-lot`;', 0],
	['{lotSitue(lot.batiment_situation, lot.nom_du_lot)}', 0],
	['{lotSitue(lot.batiment_nom, lot.nom_du_lot)}', 1],
	['{#if l.batiment_nom}', 1],
	['{bail.lot_batiment_nom}', 1],
	['{$currentUser?.batiment_nom}{imp.batiment_nom}{m.batiment_nom}', 0],
	['<!-- {lot.numero} -->', 0],
	['{ticket.numero}', 0],
	['{lot.numero_usage}', 0],
];

process.exit(
	controler({
		extensions: ['.svelte', '.ts'],
		exceptions: EXCEPTIONS,
		fautes,
		cas: CAS,
		ok: "Le nom d'un lot : lu sur l'API, jamais recomposé",
		ko: 'lecture(s) du numéro brut d’un lot, ou de son bâtiment dans l’acte',
		conseil:
			'Nommer le lot par `lot.nom_du_lot` (ou `lotSitue(batiment, nom)`, `#lib/nom-lot`), ' +
			'ou déclarer l’écran dans EXCEPTIONS avec sa raison.',
	}),
);
