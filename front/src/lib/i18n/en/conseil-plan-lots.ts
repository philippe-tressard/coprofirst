/**
 * Le domaine « conseil-plan-lots » du catalogue anglais (#3855) : Espace CS › Plan des lots — le schéma en
 * coupe de la résidence, et le lien qui y mène depuis la fiche d’un lot. La clé est le libellé français ; les
 * termes de copropriété viennent du glossaire (`GET /glossaire`) : lot → unit, bâtiment → block,
 * circulation → access route.
 * Contrôle : `npm run lint:catalogue`.
 */
export const CONSEIL_PLAN_LOTS: Record<string, string> = {
	'🏢 Plan des lots': '🏢 Unit map',
	'Où se trouve chaque lot : les bâtiments étage par étage, les sous-sols niveau par niveau, les places et les caves groupées par l’ascenseur ou l’escalier qui y mène. Un schéma, pas un plan à l’échelle.':
		'Where each unit is: the blocks floor by floor, the basements level by level, the parking spaces and cellars grouped by the lift or stairs that lead to them. A diagram, not a scale plan.',
	'lot {n}': 'unit {n}',
	'{nom}, n° {porte}': '{nom}, no. {porte}',
	'214, place 12…': '214, space 12…',
	'numéro de lot, de porte ou de place': 'unit, door or space number',
	'{n} lot trouvé': '{n} unit found',
	'{n} lots trouvés': '{n} units found',
	'Schéma, pas à l’échelle : les cases suivent les numéros, pas leur place sur le palier. Une case ouvre la fiche du lot.':
		'Diagram, not to scale: the boxes follow the numbers, not their place on the landing. A box opens the unit’s record.',
	'Impossible d’afficher le plan des lots': 'Unable to show the unit map',
	'Aucun lot enregistré.': 'No unit recorded.',
	'Sans circulation': 'No access route',
	'Non situés': 'Not located',
	'Étage non renseigné': 'Floor not recorded',
	'Bâtiment non renseigné : la fiche du lot dit ce qui manque.':
		'Block not recorded: the unit’s record says what is missing.',
	'Voir sur le plan des lots': 'See on the unit map',
};
