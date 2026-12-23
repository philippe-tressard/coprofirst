/**
 * Le domaine « conseil-plan-niveaux » du catalogue anglais (#3931) : les niveaux du plan des lots —
 * l’éditeur d’Admin › Lots, et la vue « Plan » de l’Espace CS › Plan des lots. La clé est le
 * libellé français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const CONSEIL_PLAN_NIVEAUX: Record<string, string> = {
	//  La vue « Plan »
	Coupe: 'Section',
	Vue: 'View',
	'dont {n} pas encore dessiné : il est dans la coupe.':
		'{n} of them not drawn yet: it is in the section.',
	'dont {n} pas encore dessinés : ils sont dans la coupe.':
		'{n} of them not drawn yet: they are in the section.',
	'Plan : {batiment}, {niveau}': 'Plan: {batiment}, {niveau}',
	'Fiche : {lot}': 'Record: {lot}',
	'Touchez un lot pour le nommer et ouvrir sa fiche.':
		'Tap a unit to see its name and open its record.',
	'Plan indicatif, dessiné d’après les contours du cadastre et de la BD TOPO de l’IGN. Il situe les lots ; il ne vaut ni mesurage, ni titre.':
		'Indicative plan, drawn from the land-register and IGN BD TOPO outlines. It shows where the units are; it is neither an official measurement nor a title deed.',
	'Agrandir le plan': 'Zoom the plan',
	Agrandir: 'Zoom in',
	Réduire: 'Zoom out',
	'Tout voir': 'See it all',
	//  L'atelier : choisir, créer, supprimer un niveau
	'Niveaux et zones': 'Levels and areas',
	'Chaque étage se dessine à l’échelle, dans le contour de son bâtiment. Le conseil syndical lit ce plan dans son espace.':
		'Each floor is drawn to scale, inside the outline of its block. The co-owners’ council reads this plan in its own area.',
	'Nouveau niveau': 'New level',
	'Impossible d’afficher les niveaux': 'Unable to show the levels',
	'Le plan se dessine sur un ordinateur : il y faut une souris et de la place.':
		'The plan is drawn on a computer: it takes a mouse and some room.',
	'Commun à plusieurs bâtiments': 'Shared by several blocks',
	'0 pour le rez-de-chaussée, −1 pour le premier sous-sol.':
		'0 for the ground floor, −1 for the first basement.',
	'Partir de': 'Start from',
	'Un niveau vide': 'An empty level',
	'Une copie : {niveau}': 'A copy: {niveau}',
	'Créer le niveau': 'Create the level',
	'Choisir un niveau…': 'Choose a level…',
	'{batiment}, {niveau}': '{batiment}, {niveau}',
	'Supprimer ce niveau': 'Delete this level',
	'Le niveau « {batiment}, {niveau} » et ses zones. Les lots restent.':
		'The level “{batiment}, {niveau}” and its areas. The units stay.',
	'Niveau supprimé': 'Level deleted',
	'Aucun niveau dessiné pour l’instant.': 'No level drawn yet.',
	'Les changements de ce niveau ne sont pas enregistrés.':
		'The changes to this level have not been saved.',
	'Quitter sans enregistrer': 'Leave without saving',
	//  Les contrôles
	'{places} lot placé sur {total}.': '{places} unit placed out of {total}.',
	'{places} lots placés sur {total}.': '{places} units placed out of {total}.',
	'Montrer sur le plan': 'Show on the plan',
	'{n} lot à placer : {lots}': '{n} unit to place: {lots}',
	'{n} lots à placer : {lots}': '{n} units to place: {lots}',
	'{lot} : dessiné {ecart} plus grand que ne le disent ses tantièmes':
		'{lot}: drawn {ecart} larger than its co-ownership shares suggest',
	'{lot} : dessiné {ecart} plus petit que ne le disent ses tantièmes':
		'{lot}: drawn {ecart} smaller than its co-ownership shares suggest',
	'Surfaces non comparées aux tantièmes : aucune clé de charges ne donne une part à tous les lots du niveau':
		'Areas not compared with the co-ownership shares: no service charge key gives a share to every unit on the level',
	'{lot} : à {n} m de sa circulation, une autre est plus proche':
		'{lot}: {n} m from its access route, another one is closer',
	'La cage ne tombe pas à l’aplomb de celle des autres niveaux':
		'The shaft is not in line with the one on the other levels',
	'{a} et {b} se chevauchent sur {n} m²': '{a} and {b} overlap by {n} m²',
	'{lot} sort du contour de {n} m²': '{lot} goes past the outline by {n} m²',
	//  L'éditeur
	Outil: 'Tool',
	Choisir: 'Select',
	'Cliquez une zone pour la choisir, glissez-la pour la déplacer.':
		'Click an area to select it, drag it to move it.',
	Rectangle: 'Rectangle',
	'Glissez d’un coin à l’autre. Les bords s’aimantent aux murs voisins.':
		'Drag from one corner to the other. The edges snap to the walls nearby.',
	'Couper │': 'Split │',
	'Cliquez dans une zone : elle se coupe de haut en bas à cet endroit.':
		'Click inside an area: it splits from top to bottom at that point.',
	'Couper ─': 'Split ─',
	'Cliquez dans une zone : elle se coupe de gauche à droite à cet endroit.':
		'Click inside an area: it splits from left to right at that point.',
	Porte: 'Door',
	'Cliquez un mur pour y poser une porte ; cliquez une porte pour la retirer.':
		'Click a wall to put a door in it; click a door to remove it.',
	'Nature de la zone': 'Type of area',
	'Nature à dessiner': 'Type to draw',
	'Annuler le dernier geste': 'Undo the last action',
	'Contour du niveau': 'Level outline',
	'En haut': 'At the top',
	'À droite': 'On the right',
	'En bas': 'At the bottom',
	'À gauche': 'On the left',
	'Ce qu’on voit de chaque côté': 'What each side looks onto',
	'Rue, jardin, cour…': 'Street, garden, courtyard…',
	'Un niveau garde au moins un contour.': 'A level keeps at least one outline.',
	'Niveau enregistré': 'Level saved',
	'La cage est posée sur les autres niveaux dessinés de ce bâtiment.':
		'The shaft is now on the other drawn levels of this block.',
	'Relire le niveau': 'Reload the level',
	'Changements non enregistrés': 'Unsaved changes',
	'Zones du niveau': 'Areas on this level',
	'Lot à attacher': 'Unit to attach',
	'Le niveau en cours de dessin. Les zones se règlent aussi dans la liste.':
		'The level being drawn. The areas can also be adjusted from the list.',
	'{largeur} × {hauteur} m': '{largeur} × {hauteur} m',
	'À cet étage': 'On this floor',
	Ailleurs: 'Elsewhere',
	'Gauche (m)': 'Left (m)',
	'Haut (m)': 'Top (m)',
	'Largeur (m)': 'Width (m)',
	'Hauteur (m)': 'Height (m)',
	'Le contour du niveau : ce que les murs extérieurs enferment.':
		'The level outline: what the outer walls enclose.',
	'Attacher un lot': 'Attach a unit',
	'Détacher ce lot': 'Detach this unit',
	'Choisir un lot…': 'Choose a unit…',
	'{lot}, n° {numero}': '{lot}, no. {numero}',
	'{lot}, n° {numero} (déjà dessiné)': '{lot}, no. {numero} (already drawn)',
	'Escalier ou ascenseur': 'Stairs or lift',
	'Non précisée': 'Not specified',
	'Enregistrer et reporter sur les autres niveaux': 'Save and carry over to the other levels',
	'Surface dessinée : {n} m²': 'Area drawn: {n} m²',
	'Régler sommet par sommet': 'Adjust corner by corner',
	Dupliquer: 'Duplicate',
	'Retirer du plan': 'Remove from the plan',
};
