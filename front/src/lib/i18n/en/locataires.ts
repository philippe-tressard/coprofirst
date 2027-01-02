/**
 * Le domaine « locataires » du catalogue anglais (#4323) : deux locataires sur un même lot, ceux
 * qui s'y sont suivis, la liste des baux (#4364), et le lot qui attend le conseil (#4482). La clé est le libellé français. Contrôle : `npm run lint:catalogue`.
 */
export const LOCATAIRES: Record<string, string> = {
	'Deux locataires sur un même lot': 'Two tenants in the same unit',
	'Une même famille, ou un nouveau locataire dont le prédécesseur est resté enregistré : dites lequel des deux.':
		'One family, or a new tenant whose predecessor is still recorded: say which it is.',
	'Même foyer': 'Same household',
	'Mêmes foyers': 'Same households',
	'Remplacement probable': 'Likely replacement',
	'arrivée le {date}': 'moved in on {date}',
	'compte créé le {date}': 'account created on {date}',
	'compte à valider': 'account to be approved',
	'Propriétaire : {nom}': 'Owner: {nom}',
	'Bailleur : {nom}': 'Landlord: {nom}',
	'Bailleurs : {noms}': 'Landlords: {noms}',
	'Bailleur non renseigné': 'Landlord not recorded',
	'Dupont, 214, parking 12…': 'Dupont, 214, car park 12…',
	'locataire, bailleur, lot, e-mail et téléphone': 'tenant, landlord, unit, email and phone',
	'Aucun bail ne correspond à cette recherche.': 'No lease matches this search.',
	'confirmé le {date} par {nom}': 'confirmed on {date} by {nom}',
	'Validez d’abord son compte, plus haut.': 'Approve their account first, above.',
	'Logement déjà loué à {noms} ({lots}).': 'Home already let to {noms} ({lots}).',
	'Valider le compte ne lui donne pas le logement : répondez ensuite dans « Deux locataires sur un même lot ».':
		'Approving the account does not give them the home: then answer under “Two tenants in the same unit”.',
	'Impossible de savoir si le logement est déjà loué.':
		'Unable to tell whether the home is already let.',
	'Même foyer enregistré': 'Same household recorded',
	'Enregistrer un départ': 'Record a departure',
	'Enregistrer le départ': 'Record the departure',
	'Départ enregistré': 'Departure recorded',
	'Qui est parti ?': 'Who has left?',
	'Date du départ': 'Date of departure',
	'Lots rendus : {lots}. Les badges de ces lots passent à l’autre locataire. Si la personne partie a un compte et plus aucun lot, elle passe dans les Départs.':
		'Units handed back: {lots}. The access fobs for these units go to the other tenant. If the person who left has an account and no unit left, they move to Departures.',
	'Rien à confirmer.': 'Nothing to confirm.',
	'👥 Locataires successifs, par lot': '👥 Successive tenants, by unit',
	'Impossible de lire les locataires successifs': 'Unable to load the successive tenants',
	'en place': 'current tenant',
	'du {debut} au {fin}': 'from {debut} to {fin}',
	'jusqu’au {date}': 'until {date}',
	'parti, date inconnue': 'left, date unknown',
	'Un lot déjà loué ou promis attend l’accord du conseil syndical.':
		"A unit already let or promised needs the co-owners' council's approval.",
	'Rattaché : {lots}.': 'Linked: {lots}.',
	'À votre entrée dans les lieux : {lots}.': 'When your tenancy starts: {lots}.',
	'En attente du conseil syndical : {attente}.': "Waiting for the co-owners' council: {attente}.",
};
