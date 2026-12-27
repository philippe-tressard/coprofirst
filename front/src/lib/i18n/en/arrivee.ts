/**
 * Le domaine « arrivee » du catalogue anglais (#4130) : ce qu’une personne dit de son arrivée ou de
 * son achat, à l’inscription, au profil, et ce que le conseil en lit et en fait. La clé est le
 * libellé français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ARRIVEE: Record<string, string> = {
	//  Les questions
	'-- Choisissez votre profil --': '-- Choose your profile --',
	'Votre arrivée ou votre achat': 'Your arrival or your purchase',
	'Pour aller plus vite : le conseil validera votre compte plus facilement. Vous pourrez aussi répondre plus tard.':
		"To speed things up: the co-owners' council will approve your account more easily. You can also answer later.",
	'Venez-vous d’emménager ?': 'Have you just moved in?',
	'A-t-elle emménagé récemment ?': 'Have they moved in recently?',
	'Avez-vous acheté récemment ?': 'Have you bought recently?',
	'A-t-elle acheté récemment ?': 'Have they bought recently?',
	'Date de l’achat': 'Date of purchase',
	'Début du bail': 'Start of the lease',
	'Biens concernés': 'Units concerned',
	Logement: 'Dwelling',
	Cave: 'Cellar',
	'Numéro, si vous le connaissez': 'Number, if you know it',
	'Ex. 12, ou 12, 13 s’il y en a deux': 'E.g. 12, or 12, 13 if there are two',
	'Ancien copropriétaire': 'Previous co-owner',
	'Laissez vide si vous ne savez pas.': 'Leave blank if you do not know.',
	'Est-ce un achat à plusieurs ?': 'Is it a joint purchase?',
	'Le bien appartient-il à une société (SCI…) ?': 'Does the unit belong to a company (SCI, etc.)?',
	'Nom de la société': 'Company name',
	'Nom pour l’interphone et la boîte aux lettres': 'Name for the intercom and the letterbox',
	'Seulement s’il diffère du nom du compte.': 'Only if it differs from the name on the account.',

	//  Les réponses relues
	'Emménagement récent': 'Recent move-in',
	'Achat récent': 'Recent purchase',
	'Achat à plusieurs': 'Joint purchase',
	'Société propriétaire': 'Owning company',
	'Nom pour l’interphone': 'Name for the intercom',
	'non précisé': 'not stated',
	'Réponses enregistrées': 'Answers saved',
	'Effacer mes réponses': 'Delete my answers',
	'Réponses effacées': 'Answers deleted',
	'Le conseil syndical ne les lira plus. Vous pourrez répondre à nouveau.':
		"The co-owners' council will no longer see them. You can answer again.",
	'Le conseil syndical a traité vos réponses.':
		"The co-owners' council has dealt with your answers.",
	'Vous venez d’emménager ou d’acheter ? Dites-le au conseil syndical : il mettra vos lots et vos accès à jour plus facilement. Tout est facultatif.':
		"Have you just moved in or bought? Tell the co-owners' council: they will update your units and your access more easily. Everything is optional.",
	"Vos lots, la liste des bâtiments, vos réponses sur votre arrivée et l'historique de vos demandes peuvent être absents de cet écran.":
		'Your units, the list of blocks, your answers about your arrival and the history of your requests may be missing from this screen.',

	//  Le conseil
	'Arrivée ou achat': 'Arrival or purchase',
	Compléter: 'Complete',
	'Les réponses sur l’arrivée n’ont pas pu être lues.':
		'The answers about the arrival could not be read.',
	'Déclaré par l’acheteur, à vérifier :': 'Stated by the buyer, to be checked:',
	'Enregistrer la vente : {lot}': 'Record the sale: {lot}',
	'Préparer le bail': 'Prepare the lease',
	'Préparer le bail : {lot}': 'Prepare the lease: {lot}',
	'Lot à retrouver : la vente s’enregistre sur sa fiche.':
		'Unit to be found: the sale is recorded on its page.',
	'Compte fermé ou en attente : rien à enregistrer.':
		'Account closed or pending: nothing to record.',
	Traité: 'Dealt with',
	'Noté comme traité': 'Marked as dealt with',
	'Lots au nom de la société déclarée': 'Units in the name of the company stated',
	'Le fichier du syndic met ces lots au nom de cette société. Cochez ceux qui sont à cette personne :':
		"The managing agent's file lists these units under this company. Tick those that belong to this person:",
	'Lots à ce nom de famille': 'Units under this surname',
	'Le fichier du syndic met ces lots à ce nom de famille, sans nommer cette personne en entier. Cochez ceux qui sont à elle :':
		"The managing agent's file lists these units under this surname, without naming this person in full. Tick those that belong to them:",
	'Une autre personne porte le même nom et le même prénom. Cochez les lots de celle dont voici le compte :':
		'Another person has the same surname and first name. Tick the units of the person whose account this is:',
	'Portent aussi ce nom :': 'Also have this surname:',
	'Les lots à ce nom de famille n’ont pas pu être lus.':
		'The units under this surname could not be read.',
	'Rattacher ces lots': 'Link these units',
	'Lots rattachés à ce compte.': 'The units are linked to this account.',
	'Lots de la société rattachés à ce compte.': "The company's units are linked to this account.",
	'Les lots de la société ne sont pas rattachés : {erreur}':
		"The company's units are not linked: {erreur}",
};
