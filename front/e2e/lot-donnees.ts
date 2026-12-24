/*
 *  **Un lot tel que l'API le sert** (`LotRead`, type `MonLot`) — partagé par les specs de
 *  « Mes lots » (`mes-lots-designation`, `nouvel-arrivant`). Lot FICTIF ; `champs`
 *  en change ce que le test éprouve.
 */
import type { MonLot } from '../src/lib/api/patrimoine';

export function lot(champs: Partial<MonLot>): MonLot {
	return {
		id: 1,
		numero: '901',
		type: 'appartement',
		type_appartement: 'T3',
		etage: 1,
		superficie: null,
		batiment_id: 1,
		batiment_nom: 'Bât. 1',
		batiment_situation: 'Bât. 1',
		est_logement_de_reference: true,
		type_lien: 'propriétaire',
		nature: 'logement',
		box: false,
		numero_usage: null,
		designation_reglement: null,
		nom_courant: null,
		circulation: null,
		perimetres: [
			{ code: 'bat:1', libelle: 'Bât. 1', relation: 'situe_dans', derive: true },
			{
				code: 'bat:1/escaliers',
				libelle: 'Bât. 1 › Escaliers',
				relation: 'desservi_par',
				derive: true,
			},
		],
		quotes_parts: [],
		explication: 'Ce logement est desservi par Bât. 1 › Escaliers.',
		alertes: [],
		//  Les libellés que l'API sert (#2507).
		libelle_type: 'Appartement',
		libelle_type_complet: 'Appartement – T3',
		libelle_nature: 'Logement',
		nom_du_lot: `Logement (lot\u00a0${champs.numero ?? '901'})`,
		etage_libelle: '1er',
		etage_libelle_complet: '1er étage',
		...champs,
	};
}
