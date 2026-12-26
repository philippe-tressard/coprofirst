/**
 * Le domaine « conseil-ventes » du catalogue anglais (#4129) : enregistrer la vente d’un lot depuis
 * sa fiche, et l’annuler. La clé est le libellé français ; les termes de copropriété viennent du
 * glossaire (`GET /glossaire`). Les phrases du récapitulatif, elles, arrivent traduites du serveur
 * (`utils/messages_api.json`, section `ventes`). Contrôle : `npm run lint:catalogue`.
 */
export const CONSEIL_VENTES: Record<string, string> = {
	//  La liste et l’annulation
	Annulation: 'Cancellation',
	'Annuler la vente': 'Cancel the sale',
	'Aucune vente enregistrée.': 'No sale recorded.',
	'Date de la vente': 'Date of sale',
	'Garder la vente': 'Keep the sale',
	'Le lot, les baux, les badges et les comptes reviennent à leur état d’avant la vente. Les personnes concernées sont prévenues.':
		'The unit, leases, access fobs and accounts go back to what they were before the sale. The people concerned are notified.',
	'Vente annulée': 'Sale cancelled',
	'Vente enregistrée': 'Sale recorded',
	Ventes: 'Sales',
	'À récupérer': 'To collect',

	//  Le formulaire
	Acheteur: 'Buyer',
	'Acheteur {n}': 'Buyer {n}',
	'Ajouter un acheteur': 'Add a buyer',
	'Aucun copropriétaire inscrit sur ce lot.': 'No registered co-owner for this unit.',
	'Changer d’acheteur': 'Change buyer',
	'Enregistrer une vente': 'Record a sale',
	'Garder son compte tel quel': 'Keep their account as it is',
	'Il le garde': 'They keep it',
	'Il part': 'They are leaving',
	'Il reste, comme locataire': 'They stay on as a tenant',
	'Les comptes n’ont pas pu être lus : saisissez le nom.':
		'The accounts could not be read: enter the name.',
	'Lots vendus': 'Units sold',
	'Nom ou prénom…': 'First or last name…',
	'Nom ou société': 'Last name or company',
	'Pas encore inscrit ? Saisissez son nom.': 'Not registered yet? Enter their name.',
	'Qui reprend le bail en cours ?': 'Who takes over the current lease?',
	'Rendu, ou à récupérer': 'Returned, or to be collected',
	'Retirer cet acheteur': 'Remove this buyer',
	Vendeur: 'Seller',
	'comptes du site': 'site accounts',
	'{badge}, en main de {nom}, n’est pas un badge des lots vendus':
		'{badge}, held by {nom}, is not an access fob of the units sold',
	'{nom} n’a plus de lot après cette vente': '{nom} has no unit left after this sale',
	'À préciser plus tard': 'To be specified later',

	//  Le récapitulatif
	'Ce qui change': 'What changes',
	'Ce qui ne change pas': 'What stays the same',
	'Il reste à dire si chaque badge est rendu.':
		'It remains to say whether each access fob has been returned.',
	'Il s’affiche dès qu’un acheteur est renseigné.': 'It appears as soon as a buyer is entered.',
	'Prévenus par courriel et dans l’application': 'Notified by email and in the app',
	Récapitulatif: 'Recap',
	'Récapitulatif indisponible': 'Recap unavailable',
};
