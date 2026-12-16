/**
 * Le domaine « affaires » du catalogue anglais (#3300) : affaires, Suites, fusion, kanban
 * et tableau de bord. La clé est le libellé français ; les termes de copropriété viennent
 * du glossaire (`GET /glossaire`). La suite du domaine est dans `affaires-2.ts`, sous le
 * plafond de 500 lignes. Contrôle : `npm run lint:catalogue`.
 */
export const AFFAIRES: Record<string, string> = {
	"L'actualité « {titre} »": 'The news item “{titre}”',
	"L'affaire {numero}": 'Case {numero}',
	'Commentaire ajouté': 'Comment added',
	'Entrée corrigée': 'Entry corrected',
	"L'affaire n'a pas suivi": 'The case did not follow',
	'Passer en « {etat} »': 'Move to “{etat}”',
	'Laisser ainsi': 'Leave as is',
	'Entrée supprimée': 'Entry deleted',
	'Suppression effectuée': 'Deleted',
	'Signaler cette affaire au conseil syndical':
		"Report an issue with this case to the co-owners' council",
	'15 (SAMU), 17 (Police) ou 18 (Pompiers)': '15 (ambulance), 17 (police) or 18 (fire brigade)',
	"📤 Avant d'envoyer": '📤 Before sending',
	'Voici ce qui partira, tel que les destinataires le recevront.':
		'This is what will be sent, as the recipients will receive it.',
	'Composition du message…': 'Composing the message…',
	'Aucun canal de diffusion coché': 'No sharing channel ticked',
	"L'affaire sera créée sans notification.": 'The case will be created without notification.',
	Partira: 'Will be sent',
	'Ne partira pas': 'Will not be sent',
	'À :': 'To:',
	'Ne recevront rien :': 'Will receive nothing:',
	'Objet :': 'Subject:',
	"Aperçu de l'e-mail": 'Email preview',
	"Ce message partira {contenu} : le groupe est commun à toute la copropriété, et le périmètre visé ne s'adresse pas à tous ceux qui le liraient.":
		'This message will be sent {contenu}: the group is shared by the whole co-owned building, and the targeted scope is not meant for everyone who would read it.',
	'sans son contenu': 'without its content',
	'La première photo accompagnera le message.': 'The first photo will accompany the message.',
	'Aucune photo ne partira avec ce message.': 'No photo will be sent with this message.',
	'Attribués à la création, donc absents de cet aperçu : {noms}.':
		'Assigned on creation, so missing from this preview: {noms}.',
	'Retour au formulaire': 'Back to the form',
	'Créer sans notifier': 'Create without notifying',
	'Confirmer et envoyer': 'Confirm and send',
	'rappeler le contexte, plus court…': 'recall the context, shorter…',
	'plus court, plus formel…': 'shorter, more formal…',
	'L’assistant n’a pas répondu.': 'The assistant did not respond.',
	'L’assistant travaille…': 'The assistant is working…',
	'Retravailler avec l’assistant': 'Rework with the assistant',
	'Prompt pour moduler sa réponse': 'Prompt to adjust its answer',
	'Saisissez un titre ou une description : l’assistant retravaille ce qui est écrit.':
		'Enter a title or a description: the assistant reworks what is written.',
	'L’assistant propose, vous relisez : rien ne change tant que vous n’appliquez pas. Vous pouvez le solliciter plusieurs fois.':
		'The assistant suggests, you review: nothing changes until you apply it. You can ask it several times.',
	'Proposition de l’assistant': 'Assistant’s suggestion',
	'Titre modifié': 'Title changed',
	'Description modifiée': 'Description changed',
	'L’assistant n’a rien changé au texte.': 'The assistant changed nothing in the text.',
	Appliquer: 'Apply',
	'Avertissement affaires urgentes': 'Urgent cases notice',
	'Affaires urgentes': 'Urgent cases',
	'Avertissement légal': 'Legal disclaimer',
	Fusionnée: 'Merged',
	'Fermer l’assistant': 'Close the assistant',
	'Retravailler le titre et la description avec l’assistant':
		'Rework the title and description with the assistant',
	'Numéro ou mots du titre': 'Number or words from the title',
	'Les plus récentes encore ouvertes :': 'Most recent still open:',
	'Affaires proposées': 'Suggested cases',
	'La liste des affaires n’a pas pu être chargée.': 'The list of cases could not be loaded.',
	'Aucune affaire ne correspond.': 'No case matches.',
	'Aucune affaire ouverte récente : tapez un numéro ou un mot du titre pour chercher parmi toutes.':
		'No recent open case: type a number or a word from the title to search them all.',
	'Saisie d’une affaire': 'Case entry',
	'{mode} aujourd’hui. En saisie essentielle, les autres sections se rangent dans « Plus de détails », avec leur valeur par défaut. Ce choix vaut pour votre compte, sur tous vos appareils.':
		'{mode} today. In essential entry, the other sections are tucked into “More details”, with their default value. This choice applies to your account, on all your devices.',
	'Comptes rendus indisponibles': 'Minutes unavailable',
	'Modification impossible': 'Change not possible',
	'PDF indisponible': 'PDF unavailable',
	'Comptes rendus': 'Minutes',
	'Dernier point CS / Syndic le {date}':
		"Last co-owners' council / managing agent meeting on {date}",
	'Point CS / Syndic du {date}': "Co-owners' council / managing agent meeting of {date}",
	'Compte rendu du point (PDF)': 'Meeting minutes (PDF)',
	'Rendre ce compte rendu lisible de qui lit l’affaire':
		'Make these minutes readable by whoever reads the case',
	'Réserver ce compte rendu au conseil syndical et aux présents':
		"Restrict these minutes to the co-owners' council and attendees",
	'Rouvrir à qui lit l’affaire': 'Reopen to whoever reads the case',
	"{numero} n'est pas lue par les mêmes personnes que {principale} :":
		'{numero} is not read by the same people as {principale}:',
	'Conciliation de {numero}': 'Reconciliation of {numero}',
	'La laisser hors de la fusion': 'Leave it out of the merge',
	'Impossible : {pourquoi}': 'Not possible: {pourquoi}',
	"{numero} absorbe {principale} : plus personne ne lit ce qu'il ne lisait pas.":
		'{numero} absorbs {principale}: nobody reads anything they did not read before.',
	'{numero} serait lue ainsi': '{numero} would be read as follows',
	"Perdent l'accès à un fil qu'elles lisaient : {n}.":
		'Lose access to a thread they were reading: {n}.',
	"{n} personne liront désormais ce qu'elles ne lisaient pas :":
		'{n} person will now read what they did not read before:',
	"{n} personnes liront désormais ce qu'elles ne lisaient pas :":
		'{n} people will now read what they did not read before:',
	'Je confirme que ces personnes liront désormais ce fil.':
		'I confirm that these people will now read this thread.',
	'saisie pour {nom}': 'entered for {nom}',
	'{etat} le {date}': '{etat} on {date}',
	'La demande': 'The request',
	'Saisi par {saisiPar} pour {personne}': 'Entered by {saisiPar} for {personne}',
	inconnu: 'unknown',
	'Envoyé au syndic': 'Sent to the managing agent',
	'La suite': 'The follow-up',
	'Créée le {date}': 'Created on {date}',
	'Clore et fusionner ({n})': 'Close and merge ({n})',
	'Clore sans fusionner': 'Close without merging',
	'Fusionner les affaires liées ?': 'Merge the linked cases?',
	'même besoin': 'same need',
	'même périmètre': 'same scope',
	'Impossible : {motif}.': 'Not possible: {motif}.',
	'Indisponible : une actualité réservée ne peut pas être affichée dans un hall.':
		'Unavailable: a restricted news item cannot be displayed in a hall.',
	"Génère l'affiche PDF à afficher dans le hall et l'envoie au CS du périmètre":
		"Generates the PDF notice to display in the hall and sends it to the co-owners' council of the scope",
	'Créer une annonce Hall': 'Create a hall notice',
	"L'affiche de hall est indisponible sur une actualité réservée":
		'The hall notice is unavailable for a news item restricted',
	"au périmètre ou au conseil syndical : une affiche est punaisée dans un hall et lue par n'importe qui, sans connexion.":
		"to the scope or to the co-owners' council: a notice is pinned up in a hall and read by anyone, without signing in.",
	'Annonces Hall': 'Hall notices',
	'Le {date}': 'On {date}',
	'Prévu :': 'Planned:',
	'Supprimer ce message ? Il disparaît aussi de l’Historique.':
		'Delete this message? It also disappears from the History.',
	interne: 'internal',
	'Modifier mon message': 'Edit my message',
	'Supprimer mon message': 'Delete my message',
	"Un mot, un nom, un n° d'affaire…": 'A word, a name, a case no.…',
	'n°, titre, description, catégorie, lieu, auteur, prestataire, équipement, suites, messages et pièces jointes':
		'no., title, description, category, location, author, contractor, equipment, follow-ups, messages and attachments',
	Portée: 'Scope',
	"La recherche n'a pas abouti : {erreur}": 'The search failed: {erreur}',
	'{n} affaire': '{n} case',
	'{n} affaires': '{n} cases',
	'{nombre} pour « {terme} »': '{nombre} for “{terme}”',
	'dont {n} aux Archives': 'including {n} in the Archives',
	'{n} autre aux Archives': '{n} other in the Archives',
	'{n} autres aux Archives': '{n} others in the Archives',
	'Les inclure': 'Include them',
	"Chargement de l'affaire…": 'Loading the case…',
	'{objet} modifiée': '{objet} updated',
	'{objet} publiée': '{objet} published',
	'{objet} {numero} créée': '{objet} {numero} created',
	'Erreur lors de l’enregistrement': 'Error while saving',
	'Erreur lors de la création': 'Error while creating',
	'Ex : Ascenseur bâtiment A en panne': 'E.g.: Fault on the block A lift',
	'Historique des demandes ({n})': 'Request history ({n})',
	Date: 'Date',
	'Changement demandé': 'Change requested',
	'Motif refus': 'Reason for refusal',
	Kanban: 'Kanban',
	'Voir le Kanban complet →': 'See the full Kanban →',
	'Aucun dossier actif.': 'No active case.',
	'Déplier cette étape': 'Expand this stage',
	'Replier cette étape': 'Collapse this stage',
	'Colonne précédente': 'Previous column',
	'Colonne suivante': 'Next column',
	'+{n} élément': '+{n} item',
	'+{n} éléments': '+{n} items',
	'voir tout': 'see all',
	'Fusionner les affaires liées': 'Merge the linked cases',
	'La fusion s’enregistre seule : ce que vous n’avez pas enregistré dans la correction est abandonné.':
		'The merge saves on its own: whatever you have not saved in the correction is discarded.',
	'Moyennes des affaires closes': 'Averages of closed cases',
	'Durée moyenne': 'Average duration',
	'aucune à mesurer': 'none to measure',
	"en moyenne, après l'ouverture": 'on average, after opening',
	'Relances au syndic': 'Reminders to the managing agent',
	'{n} par affaire': '{n} per case',
	'Réaction après relance': 'Response after reminder',
	'en moyenne, {sur}': 'on average, {sur}',
	'Temps moyen par étape du kanban, en jours ouvrés':
		'Average time per kanban stage, in working days',
	Étape: 'Stage',
	'Une synthèse validée accompagne cette affaire': 'An approved summary comes with this case',
	'Affaires retenues': 'Selected cases',
	'créée le {date}': 'created on {date}',
	'Retirer ce lien': 'Remove this link',
	'Retirer le lien avec {numero} — {titre}': 'Remove the link with {numero} — {titre}',
	Fusionner: 'Merge',
	'Celle-ci et ses affaires liées enregistrées, si elles portent le même besoin.':
		'This one and its saved linked cases, if they concern the same need.',
	'Le lien vaut dans les deux sens : l’autre affaire citera celle-ci.':
		'The link works both ways: the other case will refer to this one.',
	"rien ne part à l'extérieur": 'nothing goes out',
	'{n} envoi(s) prévu(s)': '{n} send(s) planned',
	'Message interne (visible par le conseil syndical uniquement)':
		"Internal message (visible to the co-owners' council only)",
	'Les fichiers ne sont pas envoyés via WhatsApp, uniquement le texte.':
		'Files are not sent via WhatsApp, only the text.',
	'ℹ️ En plus de ces cases, chacun est prévenu selon les réglages de son profil':
		'ℹ️ On top of these boxes, everyone is notified according to their profile settings',
	'dont le conseil syndical du périmètre pour chaque nouvelle affaire.':
		"including the co-owners' council of the scope for each new case.",
	'Notifier une adresse email externe': 'Notify an external email address',
	'contact@example.com': 'contact@example.com',
	'Prestataire créé': 'Contractor created',
	'Prestataire n° {id}': 'Contractor no. {id}',
	'hors contrat': 'outside contract',
	"Le menu des prestataires est vide : ce n'est pas qu'il n'en existe aucun.":
		'The contractor menu is empty: it does not mean there are none.',
	'Prestataires retenus': 'Selected contractors',
	'Monter {nom}': 'Move {nom} up',
	'Descendre {nom}': 'Move {nom} down',
	'Ajouter un prestataire': 'Add a contractor',
	'— Ajouter —': '— Add —',
	"Cadre de l'intervention": 'Basis of the work',
	'Hors contrat': 'Outside contract',
	'Sous contrat : {libelle}': 'Under contract: {libelle}',
	'Nom du prestataire': 'Contractor name',
	"Fusionnez seulement les affaires qui portent le {besoin} sur le {perimetre}. Leurs suites rejoindront {numero} dans l'ordre chronologique, elles seront closes en même temps ({etat}), et la synthèse de clôture les couvrira toutes. Une fusion ne se défait pas.":
		'Only merge cases that concern the {besoin} in the {perimetre}. Their follow-ups will join {numero} in chronological order, they will be closed at the same time ({etat}), and the closing summary will cover them all. A merge cannot be undone.',
	'Fusionnez seulement les affaires qui portent le {besoin}.':
		'Only merge cases that concern the {besoin}.',
	'Le conseil syndical et le syndic seront notifiés immédiatement. En cas de danger immédiat, composez le {numeros}.':
		"The co-owners' council and the managing agent will be notified immediately. In case of immediate danger, call {numeros}.",
	"Une affiche PDF sera générée à partir du titre, du contenu, du périmètre et de l'image de cette actualité, puis envoyée aux membres du CS du périmètre. Elle sera consultable dans {rubrique}.":
		"A PDF notice will be generated from the title, content, scope and image of this news item, then sent to the co-owners' council members of the scope. It will be available in {rubrique}.",
	'Fusionnée dans {affaire} : son suivi se poursuit là-bas.':
		'Merged into {affaire}: its follow-up continues there.',
	'Fusionnée dans une autre affaire, où son suivi se poursuit.':
		'Merged into another case, where its follow-up continues.',
};
