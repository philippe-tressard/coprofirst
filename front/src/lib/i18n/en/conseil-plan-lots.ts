/**
 * Le domaine « conseil-plan-lots » du catalogue anglais (#3855) : Espace CS › Plan des lots — le schéma en
 * coupe de la résidence, et le lien qui y mène depuis la fiche d’un lot. La clé est le libellé français ; les
 * termes de copropriété viennent du glossaire (`GET /glossaire`) : lot → unit, bâtiment → block,
 * circulation → access route.
 * Contrôle : `npm run lint:catalogue`.
 */
export const CONSEIL_PLAN_LOTS: Record<string, string> = {
	'🏢 Plan des lots': '🏢 Unit map',
	'Où se trouve chaque lot : les bâtiments étage par étage, les sous-sols niveau par niveau, les places et les caves groupées par l’ascenseur ou l’escalier qui y mène. Au-dessus, le plan à l’échelle des bâtiments, dès que l’administration a situé la résidence.':
		'Where each unit is: the blocks floor by floor, the basements level by level, the parking spaces and cellars grouped by the lift or stairs that lead to them. Above it, the scale plan of the blocks, once the administration has located the residence.',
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
	//  Le plan à l'échelle (#3930) : Admin › Lots, et sa lecture au-dessus du schéma en coupe.
	'Plan de la résidence': 'Residence plan',
	'Impossible de lire le plan de la résidence': 'Unable to read the residence plan',
	'Impossible d’afficher le plan': 'Unable to show the plan',
	'Le contour des bâtiments, lu dans le cadastre et la BD TOPO de l’IGN à partir de l’adresse de la copropriété. Seule l’adresse part, et seule la géométrie est gardée.':
		'The outline of the blocks, read from the land register and the IGN BD TOPO from the co-owned building’s address. Only the address is sent, and only the geometry is kept.',
	'Situer la résidence': 'Locate the residence',
	'Situer à nouveau': 'Locate again',
	'Adresse reconnue : {adresse}. Cochez la ou les parcelles de la résidence.':
		'Address recognised: {adresse}. Tick the residence’s plot or plots.',
	'Les parcelles autour de l’adresse ; le point marque l’adresse.':
		'The plots around the address; the dot marks the address.',
	Parcelles: 'Plots',
	'{parcelle} — {surface} m², à {distance} m': '{parcelle} — {surface} m², {distance} m away',
	'Lire les bâtiments': 'Read the blocks',
	'{n} contours lus': '{n} outlines read',
	'Le contour des bâtiments de la résidence, à l’échelle.':
		'The outline of the residence’s blocks, to scale.',
	'Tourner le plan': 'Turn the plan',
	'{n} m': '{n} m',
	'Tourner de 5° à gauche': 'Turn 5° to the left',
	'Tourner de 5° à droite': 'Turn 5° to the right',
	'↺ quart de tour': '↺ quarter turn',
	'↻ quart de tour': '↻ quarter turn',
	'Contour {n} — {surface} m² au sol': 'Outline {n} — {surface} m² of ground',
	'La résidence n’est pas encore située. Le service « Plan des lots : contours du cadastre » s’active dans Admin › Services.':
		'The residence has not been located yet. The “Unit map: land-register outlines” service is turned on in Admin › Services.',
};
