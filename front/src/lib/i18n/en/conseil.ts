/**
 * Le domaine « conseil » du catalogue anglais (#3301) : l’Espace CS : annuaire, accès, affiches de hall, courriels des affaires, validation des comptes. La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const CONSEIL: Record<string, string> = {
	'Consignes de la fiche arrivant': 'Instructions on the newcomer sheet',
	'Voté en AG': 'Voted at the general meeting',
	'ex. 2024': 'e.g. 2024',
	'URL communauté WhatsApp': 'WhatsApp community URL',
	'https://chat.whatsapp.com/...': 'https://chat.whatsapp.com/...',
	'Conseil Syndical enregistré': "Co-owners' Council saved",
	'AG {annee}': 'General meeting {annee}',
	'Année AG non renseignée': 'General meeting year not set',
	'Gestionnaire du Site': 'Website administrator',
	'🏢 Gestionnaire du Site': '🏢 Website administrator',
	'👑 Président': '👑 Chair',
	'Remplacer le président': 'Replace the chair',
	Remplacer: 'Replace',
	'Un président existe déjà ({actuel}).': 'A chair already exists ({actuel}).',
	'Voulez-vous remplacer par {nouveau} ?': 'Do you want to replace them with {nouveau}?',
	'{nom} est maintenant président du CS': "{nom} is now chair of the co-owners' council",
	'+ Nouveau membre CS': "+ New co-owners' council member",
	'Inscrit lié': 'Linked account',
	'Inscrit lié : {nom}': 'Linked account: {nom}',
	'Aucun inscrit lié': 'No linked account',
	'Fiche liée à un autre inscrit': 'Record linked to another account',
	'{fiche} : cette fiche reste liée à un autre inscrit, {inscrit}. Les résidents y verront la photo de ce compte.':
		"{fiche}: this record is still linked to another account, {inscrit}. Residents will see that account's photo on it.",
	'Si ce n’est plus la même personne, revenez à la fiche et cliquez sur « Délier ».':
		'If this is no longer the same person, go back to the record and click “Unlink”.',
	'Garder le lien': 'Keep the link',
	'Revenir à la fiche': 'Back to the record',
	'La fiche est enregistrée, et reste liée à {inscrit}. Pour retirer ce lien, cliquez sur « Délier », puis enregistrez.':
		'The record is saved, and is still linked to {inscrit}. To remove this link, click “Unlink”, then save.',
	'Le nouvel ordre n’est pas enregistré : il le sera avec la fiche.':
		'The new position is not saved: it will be saved with the record.',
	'Le nouvel ordre n’est pas enregistré. {motif}': 'The new position is not saved. {motif}',
	Délier: 'Unlink',
	'Aucun inscrit lié : il en faut un seul à ce prénom et ce NOM':
		'No linked account: exactly one must have this first name and SURNAME',
	Civilité: 'Title',
	'Enregistrer ce membre': 'Save this member',
	'Erreur chargement annuaire': 'Error loading the directory',
	'{motif} pour {nom}': '{motif} for {nom}',
	'{nom} enregistré': '{nom} saved',
	'Au moins un téléphone requis': 'At least one phone number required',
	'Définir interlocuteur principal': 'Set as main contact',
	'+ Nouveau membre Syndic': '+ New managing agent member',
	'Syndic enregistré': 'Managing agent saved',
	'Interlocuteur principal du syndic': "Managing agent's main contact",
	'⭐ Interlocuteur principal': '⭐ Main contact',
	'ex. Directeur de gérance': 'e.g. Property manager',
	Téléphones: 'Phones',
	'ex. 01 23 45 67 89': 'e.g. 01 23 45 67 89',
	'Retirer ce numéro': 'Remove this number',
	'+ N° de téléphone': '+ Phone number',
	'Nom du syndic': 'Managing agent name',
	'ex. Cabinet Bertrand': 'e.g. Bertrand Agency',
	'contrat de syndic': 'managing agent contract',
	"Aucun contrat désigné : cette saisie s'affiche.":
		'No contract designated: this entry is displayed.',
	'ex. 12 rue des Lilas, 75015 Paris': 'e.g. 12 rue des Lilas, 75015 Paris',
	'Espace client (site web)': 'Client portal (website)',
	'https://...': 'https://...',
	'Nom du syndic non renseigné': 'Managing agent name not set',
	'Consignes enregistrées': 'Instructions saved',
	'Phrase d’accueil': 'Welcome sentence',
	Texte: 'Text',
	'Retirer cette rubrique': 'Remove this section',
	'+ Nouvelle rubrique': '+ New section',
	'Une ligne par consigne. {gras} s’imprime en gras ; {syndic} est remplacé par le nom du syndic du contrat en cours, {site} par l’adresse du site.':
		'One line per instruction. {gras} prints in bold; {syndic} is replaced by the name of the managing agent on the current contract, {site} by the site address.',
	'**texte**': '**text**',
	'Modèle générique : la résidence n’a pas encore écrit les siennes.':
		'Generic template: the residence has not written its own yet.',
	'Modifier les consignes': 'Edit the instructions',
	//  La version anglaise des consignes, relue par le conseil (#3338).
	'Consignes de la fiche arrivant, en anglais': 'Instructions on the newcomer sheet, in English',
	'Modèle traduit': 'Translated template',
	'Aucune version anglaise': 'No English version',
	'À relire': 'To review',
	'À traduire': 'To translate',
	Périmée: 'Out of date',
	'La résidence garde le modèle : sa traduction est servie aux lecteurs anglais.':
		'The residence keeps the template: its translation is shown to English readers.',
	'Les lecteurs anglais lisent les consignes en français.':
		'English readers see the instructions in French.',
	'Proposition du produit, pas encore servie : les lecteurs anglais lisent le français tant que vous ne l’avez pas validée.':
		'Suggested by the product, not shown yet: English readers see the French until you approve it.',
	'Les lecteurs anglais lisent cette version.': 'English readers see this version.',
	'Le français a changé depuis la traduction : relisez-la. Elle reste servie jusque-là.':
		'The French has changed since the translation: please review it. It is still shown until then.',
	'Le français a changé depuis la traduction : relisez-la.':
		'The French has changed since the translation: please review it.',
	'Version anglaise validée': 'English version approved',
	'Proposition enregistrée, non servie': 'Suggestion saved, not shown',
	'Validée : la servir aux lecteurs anglais': 'Approved: show it to English readers',
	'Le français est rappelé au-dessus de chaque champ. Mêmes conventions : une ligne par consigne, {gras} en gras, {syndic} et {site} remplis à l’impression.':
		'The French is shown above each field. Same conventions: one line per instruction, {gras} in bold, {syndic} and {site} filled in when printed.',
	'Valider et servir': 'Approve and show',
	'Relire la version anglaise': 'Review the English version',
	'Nouvel Arrivant': 'Newcomer',
	'nouveau résident': 'new resident',
	"À cocher uniquement pour un {resident} qui emménage dans la copropriété. Déclenche automatiquement : message de bienvenue, envoi des consignes de copropriété, demande d'étiquette de boîte aux lettres auprès du syndic, et demande d'ajout sur l'interphone auprès du Conseil Syndical. {exclusion}":
		"Tick only for a {resident} moving into the co-owned building. Automatically triggers: a welcome message, the co-owned building's instructions, a letterbox label request to the managing agent, and a request to the co-owners' council to be added to the intercom. {exclusion}",
	'Ne pas cocher pour un résident existant qui crée simplement son compte.':
		'Do not tick for an existing resident who is simply creating their account.',
	'Bâtiment / logement': 'Block / home',
	'Ex: Bât. A, Apt. 12…': 'E.g. Block A, Flat 12…',
	'Ancien résident': 'Previous resident',
	"Nom de l'ancien occupant…": 'Name of the previous occupant…',
	'✓ Approuver': '✓ Approve',
	'✗ Rejeter': '✗ Reject',
	'Compte(s) à valider': 'Account(s) to approve',
	"Demande(s) d'accès": 'Access request(s)',
	'Comptes en attente de validation': 'Accounts awaiting approval',
	'Aucun compte en attente.': 'No pending account.',
	'👤 Aidé : {nom}': '👤 Helped: {nom}',
	"Demandes d'accès (badges / télécommandes)": 'Access requests (access fobs / remotes)',
	'Aucune demande en attente.': 'No pending request.',
	'Compte approuvé': 'Account approved',
	'Compte rejeté': 'Account rejected',
	'Bât. #{id}': 'Block #{id}',
	"Les numéros de bâtiment peuvent s'afficher « Bât. ? » — faute d'avoir pu les lire.":
		'Block numbers may show as “Block ?” — they could not be read.',
	Reporting: 'Reporting',
	'Redirection vers Ma résidence › Règlement…': 'Redirecting to My residence › Rules…',
	'Tous les badges de la copropriété': 'All the access fobs of the co-owned building',
	enregistrer: 'record',
	"Qui détient quoi, badges Vigik et télécommandes confondus. Le conseil syndical peut {enregistrer} un accès pour un copropriétaire ou un prestataire, le {corriger} et l'{exporter} ; un résident déclare les siens depuis son espace, et l'import Excel les enregistre en masse.":
		"Who holds what, Vigik access fobs and remotes alike. The co-owners' council can {enregistrer} an access for a co-owner or a contractor, {corriger} it and {exporter} it; a resident declares their own from their space, and the Excel import records them in bulk.",
	corriger: 'correct',
	exporter: 'export',
	'Seul un administrateur retire définitivement une ligne.':
		'Only an administrator permanently removes a line.',
	'Trier par une autre colonne que le porteur déplie toute la liste.':
		'Sorting by any column other than the holder expands the whole list.',
	'Porteur non renseigné': 'Holder not recorded',
	'4521, Dupont, appartement 12…': '4521, Dupont, flat 12…',
	'code, porteur et lot': 'code, holder and unit',
	'⬇️ Exporter {type}': '⬇️ Export {type}',
	'Impossible d’afficher les badges': 'Unable to display the access fobs',
	'Aucun badge enregistré': 'No access fob recorded',
	'Les badges apparaissent ici une fois l’import Excel résolu, ou déclarés par leurs porteurs.':
		'Access fobs appear here once the Excel import is resolved, or when declared by their holders.',
	'Aucun badge ne correspond à cette recherche.': 'No access fob matches this search.',
	'{n} badge': '{n} access fob',
	'{n} badges': '{n} access fobs',
	'sur {total}': 'of {total}',
	'Supprimer définitivement {type} {code} ? Pour un badge perdu ou rendu, préférer le statut : il garde la trace que ce badge a existé, et donc qu’il circule.':
		'Permanently delete {type} {code}? For a lost or returned access fob, prefer the status: it keeps a record that this access fob existed, and so that it is in circulation.',
	'Accès supprimé': 'Access deleted',
	'Chargement impossible': 'Unable to load',
	'Enregistrer un accès': 'Record an access',
	'Écarts entre les badges et leurs lots': 'Differences between access fobs and their units',
	Porteur: 'Holder',
	'Chez le locataire': 'With the tenant',
	'Sans compte': 'No account',
	'Corriger cet accès': 'Correct this access',
	Modifié: 'Modified',
	'4521, 417D5927…': '4521, 417D5927…',
	"La référence gravée sur l'objet, telle qu'elle s'y lit.":
		'The reference engraved on the item, as it reads.',
	'✅ Actif': '✅ Active',
	'⏸️ Suspendu': '⏸️ Suspended',
	'🔎 Perdu': '🔎 Lost',
	"Un badge perdu ou suspendu reste dans le parc : c'est ce qui permet de savoir qu'il circule. Seul un administrateur peut retirer une ligne saisie par erreur.":
		'A lost or suspended access fob stays in the inventory: that is how we know it is in circulation. Only an administrator can remove a line entered by mistake.',
	'{n} lieu(x)': '{n} place(s)',
	'déduit du lot': 'deduced from the unit',
	'Ce que ses lots justifient': 'What their units justify',
	'Proposition reprise': 'Suggestion taken up',
	'Reprendre la proposition': 'Take up the suggestion',
	"Ce que le badge ouvre. Laissé vide à la création, il est déduit : le ou les bâtiments des lots du porteur. Actif, il reçoit aussi d'office les accès fixes des badges, réglés dans Admin › Copropriété › Périmètres, et la copropriété entière s'enregistre bâtiment par bâtiment. La proposition ne coche rien d'elle-même : reprise, elle se retranche dans la liste avant d'enregistrer.":
		"What the access fob opens. Left empty on creation, it is deduced: the block or blocks of the holder's units. When active, it also gets the fixed access of access fobs by default, set in Admin › Co-owned building › Scopes, and the whole co-owned building is saved block by block. The suggestion ticks nothing by itself: once taken up, it can be trimmed in the list before saving.",
	'Ce que la télécommande ouvre. Laissé vide, elle reçoit les accès fixes des télécommandes, réglés dans Admin › Copropriété › Périmètres.':
		'What the remote opens. Left empty, it gets the fixed access of remote controls, set in Admin › Co-owned building › Scopes.',
	'Exception décidée par le conseil syndical': "Exception decided by the co-owners' council",
	"Ce qu'il ouvre n'est alors ni complété ni jugé sur la règle de la copropriété. Le motif se note dans le commentaire.":
		"What it opens is then neither completed nor assessed against the co-owned building's rule. The reason goes in the comment.",
	"Le motif d'une exception, une difficulté…": 'The reason for an exception, a difficulty…',
	'Lu par le conseil syndical seul : le porteur ne le voit pas.':
		"Read by the co-owners' council only: the holder does not see it.",
	'Exception CS': "Co-owners' council exception",
	"Note pour l'occupant": 'Note for the occupant',
	"Ce qu'il ouvre depuis sa reprogrammation, où le rapporter…":
		'What it opens since it was reprogrammed, where to return it…',
	"Lue dans « Mes lots & accès » par les copropriétaires du lot et, s'il lui est remis, par le locataire. Elle parle du badge : elle reste quand il change de mains.":
		'Read in “My units & access” by the co-owners of the unit and, if it is handed over to them, by the tenant. It is about the access fob: it stays when it changes hands.',
	'Commentaire du conseil': "Comment by the co-owners' council",
	"Pour l'occupant :": 'For the occupant:',
	'Note du conseil syndical :': "Note from the co-owners' council:",
	'Modifié le {date}': 'Modified on {date}',
	'Écarts entre les télécommandes et leurs accès fixes':
		'Differences between remote controls and their fixed access',
	renseigné: 'filled in',
	'ses accès fixes': 'its fixed access',
	'Dossier lié': 'Linked case',
	'TK-241422': 'TK-241422',
	"Le geste s'inscrit alors dans le fil de ce dossier. Un numéro inconnu refuse l'enregistrement plutôt que de perdre le lien en silence.":
		"The action is then recorded in this case's thread. An unknown number blocks saving rather than silently losing the link.",
	'Lot et porteur': 'Unit and holder',
	'— aucun lot —': '— no unit —',
	'Le badge appartient au lot : tous ses copropriétaires en sont porteurs, conjoint compris.':
		'The access fob belongs to the unit: all its co-owners hold it, spouse included.',
	'En main': 'In hand',
	'— personne de connu —': '— nobody known —',
	"Qui l'a en main, si on le sait. Les locataires viennent de l'onglet Baux, inscrits ou non.":
		'Who has it in hand, if known. Tenants come from the Leases tab, with or without an account.',
	'Locataires (Baux)': 'Tenants (Leases)',
	'Détenu par': 'Held by',
	'Un lot ou un résident': 'A unit or a resident',
	'Un prestataire': 'A contractor',
	'— choisir un prestataire —': '— choose a contractor —',
	"Le ménage, l'ascensoriste : ni lot ni compte. La fiche se crée dans le carnet d'entretien, onglet Prestataires ; personne n'est prévenu dans l'application.":
		'The cleaning company, the lift contractor: neither a unit nor an account. The record is created in the maintenance log, Contractors tab; no one is notified in the app.',
	'à choisir': 'to be chosen',
	"Ce que le badge du prestataire ouvre, choisi par le conseil : rien ne se déduit, il n'a pas de lot. Un Vigik actif qui ouvre un bâtiment reçoit aussi d'office les accès fixes des badges, réglés dans Admin › Copropriété › Périmètres.":
		"What the contractor's access fob opens, chosen by the co-owners' council: nothing is deduced, it has no unit. An active Vigik access fob that opens a block also automatically receives the fixed accesses of access fobs, set in Admin › Co-owned building › Scopes.",
	'Modifié le {date} par {nom}': 'Modified on {date} by {nom}',
};
