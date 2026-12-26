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
	'Le lot, les baux, les badges et les comptes reviennent à leur état d’avant la vente. Un badge confié à une personne extérieure ne lui est pas rendu. Les personnes concernées sont prévenues.':
		'The unit, leases, access fobs and accounts go back to what they were before the sale. An access fob entrusted to an outside person is not given back to them. The people concerned are notified.',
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
	'Non, il le garde': 'No, they keep it',
	'Oui, son accès prend fin': 'Yes, their access ends',
	'Nom ou prénom…': 'First or last name…',
	'Nom ou société': 'Last name or company',
	'Pas encore inscrit ? Saisissez son nom.': 'Not registered yet? Enter their name.',
	'Qui reprend le bail en cours ?': 'Who takes over the current lease?',
	'Rendu, ou à récupérer': 'Returned, or to be collected',
	'Retirer cet acheteur': 'Remove this buyer',
	Vendeur: 'Seller',
	'comptes du site': 'site accounts',
	'{nom} a aussi accès à : {lot}. Est-ce pour le vendeur ?':
		'{nom} also has access to: {lot}. Is it for the seller?',
	'{badge}, en main de {nom}, n’est pas un badge des lots vendus':
		'{badge}, held by {nom}, is not an access fob of the units sold',
	'{nom} n’a plus de lot après cette vente': '{nom} has no unit left after this sale',
	'À préciser plus tard': 'To be specified later',

	//  Le récapitulatif
	'Ce qui change': 'What changes',
	'Ce qui ne change pas': 'What stays the same',
	'Il reste à répondre aux questions sur le vendeur.':
		'The questions about the seller still need an answer.',
	'Il s’affiche dès qu’un acheteur est renseigné.': 'It appears as soon as a buyer is entered.',
	'Prévenus par courriel et dans l’application': 'Notified by email and in the app',
	Récapitulatif: 'Recap',
	'Récapitulatif indisponible': 'Recap unavailable',
	'Confirmer l’acheteur': 'Confirm the buyer',
	'{compte} est bien l’acheteur noté « {nom} » ? Ce compte devient copropriétaire des lots de la vente, et le nom noté est effacé.':
		'Is {compte} the buyer noted as “{nom}”? This account becomes co-owner of the units sold, and the noted name is erased.',
	'C’est l’acheteur': 'This is the buyer',
	'Corriger ou effacer le nom': 'Correct or erase the name',
	'Effacer le nom': 'Erase the name',
	'Nom corrigé': 'Name corrected',
	'Nom effacé': 'Name erased',
	'Le nom « {nom} » sera effacé. La vente reste enregistrée, mais le site ne pourra plus reconnaître l’acheteur : il faudra relier son compte au lot depuis l’administration.':
		'The name “{nom}” will be erased. The sale stays recorded, but the site will no longer be able to recognise the buyer: their account will have to be linked to the unit from the administration.',
	'Acheteur reconnu': 'Buyer recognised',
	'Texte copié': 'Text copied',
	'{nom} n’a pas de compte reconnu.': '{nom} has no recognised account.',
	'Choisir son compte': 'Choose their account',
	'Les comptes n’ont pas pu être lus.': 'The accounts could not be read.',
	'Le site ne peut pas lui écrire. Remettez-lui ce texte dans le mois, avec les documents d’arrivée.':
		'The website cannot write to them. Give them this text within a month, with the arrival documents.',
	'Copier le texte français': 'Copy the French text',
	'Copier le texte anglais': 'Copy the English text',
	'Le texte à lui remettre a besoin de l’adresse où exercer ses droits. L’administrateur la renseigne dans Admin › Légal.':
		'The text to give them needs the address for exercising their rights. The administrator enters it in Admin › Legal.',
};
