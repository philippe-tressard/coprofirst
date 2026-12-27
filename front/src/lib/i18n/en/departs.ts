/**
 * Le domaine « departs » du catalogue anglais (#4132) : les comptes des personnes parties, que le
 * conseil garde ouverts ou ferme. La clé est le libellé français.
 * Contrôle : `npm run lint:catalogue`.
 */
export const DEPARTS: Record<string, string> = {
	Départs: 'Departures',
	'Après une fin de bail ou une vente enregistrée, une personne que plus rien ne rattache à la copropriété est prévenue, puis son compte se ferme.':
		'Once the end of a lease or a sale is recorded, a person whom nothing links to the co-owned building any longer is told, and their account then closes.',
	'Aucun compte à fermer.': 'No account to close.',
	'Départ le {date}': 'Left on {date}',
	'Message à envoyer': 'Message to be sent',
	'Se ferme le {date}': 'Account closes on {date}',
	'Message non parti': 'Message not sent',
	'Gardé ouvert': 'Kept open',
	'Fermé le {date}': 'Account closed on {date}',
	'Aucun départ enregistré': 'No departure recorded',
	'Garder ouvert': 'Keep open',
	'Ne plus garder ouvert': 'Stop keeping open',
	'Fermer maintenant': 'Close now',
	'Fermer le compte': 'Close the account',
	'Fermer maintenant le compte de {nom} ?': 'Close the account of {nom} now?',
	'Garder ouvert le compte de {nom} ?': 'Keep the account of {nom} open?',
	'Écrivez un motif': 'Write a reason',
	'La personne peut demander ce motif au conseil syndical.':
		"The person may ask the co-owners' council for this reason.",
	'Compte fermé': 'Account closed',
	'Compte gardé ouvert': 'Account kept open',
	'La personne sera prévenue, puis son compte se fermera':
		'The person will be told, and their account will then close',
	'Sans lien ni départ enregistré': 'No link and no departure recorded',
	'Ces comptes restent ouverts. Il leur manque peut-être un lot ou un bail ; si la personne est partie, enregistrez la fin du bail ou la vente.':
		'These accounts stay open. A unit or a lease may be missing; if the person has left, record the end of the lease or the sale.',
	'Comptes fermés après un départ': 'Accounts closed after a departure',
};
