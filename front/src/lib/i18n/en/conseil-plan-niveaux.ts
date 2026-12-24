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
	//  Le nom d'un local et les signes (#3999)
	Repère: 'Marker',
	'Cliquez là où se trouve le repère choisi : extincteur, bacs de tri, sortie…':
		'Click where the chosen marker is: fire extinguisher, recycling bins, exit…',
	'Repère à poser': 'Marker to place',
	'Vers où': 'Pointing',
	'Nom du local': 'Room name',
	'Poubelles, local vélos…': 'Bins, bike store…',
	'Ce qu’il est, jamais le nom d’une personne. Les résidents ne le voient pas.':
		'What it is, never a person’s name. Residents do not see it.',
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
	'{lots} : la pièce dessinée réunit plusieurs lots, son emplacement exact n’y figure pas.':
		'{lots}: the room drawn holds several units; its exact position is not shown.',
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
	'{lot} (déjà dessiné)': '{lot} (already drawn)',
	'Escalier ou ascenseur': 'Stairs or lift',
	'Non précisée': 'Not specified',
	'Enregistrer et reporter sur les autres niveaux': 'Save and carry over to the other levels',
	'Surface dessinée : {n} m²': 'Area drawn: {n} m²',
	'Régler sommet par sommet': 'Adjust corner by corner',
	Dupliquer: 'Duplicate',
	'Retirer du plan': 'Remove from the plan',
	//  Le découpage par les tantièmes (#3932)
	'Découper par les tantièmes': 'Divide by co-ownership shares',
	'Aperçu du découpage': 'Preview of the division',
	'Rien ne change tant que vous n’avez pas gardé ce découpage.':
		'Nothing changes until you keep this division.',
	'Rangez les lots comme on les rencontre le long du couloir : leurs surfaces suivent leurs tantièmes, un balcon comptant pour moitié. C’est un premier jet, à corriger sur le plan.':
		'Arrange the units as you meet them along the corridor: their areas follow their co-ownership shares, a balcony counting for half. This is a first draft, to correct on the plan.',
	'Aucun couloir n’est dessiné. Dessinez-le d’abord, avec les cages : le découpage les contourne.':
		'No corridor is drawn. Draw it first, along with the shafts: the division goes around them.',
	'Aucune clé de charges ne couvre ces lots : l’étage est partagé en surfaces égales, sans tantièmes.':
		'No service charge key covers these units: the floor is divided into equal areas, without co-ownership shares.',
	'Rangée du haut, de gauche à droite': 'Top row, left to right',
	'Rangée du bas, de gauche à droite': 'Bottom row, left to right',
	'Rangée de gauche, de haut en bas': 'Left row, top to bottom',
	'Rangée de droite, de haut en bas': 'Right row, top to bottom',
	'Écart entre la surface et les tantièmes': 'Gap between the area and the co-ownership shares',
	'Sans tantièmes : surface moyenne': 'No co-ownership shares: average area',
	'Aussi sur un autre étage : une part de ses tantièmes':
		'Also on another floor: part of its co-ownership shares',
	'Changer de rangée': 'Change row',
	'Changer {nom} de rangée': 'Move {nom} to the other row',
	'Ne pas placer': 'Leave out',
	'Ne pas placer {nom}': 'Leave out {nom}',
	'Aucun lot de ce côté.': 'No unit on this side.',
	'Ajouter un lot au découpage': 'Add a unit to the division',
	'{n} zone de lot déjà dessinée sera remplacée, avec ses portes.':
		'{n} unit area already drawn will be replaced, along with its doors.',
	'{n} zones de lot déjà dessinées seront remplacées, avec leurs portes.':
		'{n} unit areas already drawn will be replaced, along with their doors.',
	'La place manque pour ces lots : changez-en un de côté, ou retirez-le.':
		'There is not enough room for these units: move one to the other side, or remove it.',
	'{n} m² restent sans zone.': '{n} m² are left without an area.',
	'Remplacer par ce découpage': 'Replace with this division',
	'Garder ce découpage': 'Keep this division',
};
