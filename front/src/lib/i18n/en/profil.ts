/**
 * Le domaine « profil » du catalogue anglais (#3300) : le Profil et ses réglages (compte,
 * thème, décor, TV, notifications, personnes masquées, RGPD), les notifications et l’onglet
 * SMTP. La clé est le libellé français ; les termes de copropriété viennent du glossaire
 * (`GET /glossaire`). Contrôle : `npm run lint:catalogue`.
 */
export const PROFIL: Record<string, string> = {
	'Un lien de confirmation partira à la nouvelle adresse et un avis à l’actuelle, qui reste celle du compte jusqu’à ce que son titulaire clique sur le lien.':
		'A confirmation link will be sent to the new address and a notice to the current one, which remains the account’s address until its holder clicks the link.',
	'Un lien de confirmation partira à la nouvelle adresse et un avis à l’actuelle, qui reste celle de votre compte{tiret}connexion comprise{tiret}jusqu’à ce que vous cliquiez sur le lien.':
		'A confirmation link will be sent to the new address and a notice to the current one, which remains your account’s address{tiret}sign-in included{tiret}until you click the link.',
	'Valeur masquée': 'Hidden value',
	Changer: 'Change',
	'Saisissez la nouvelle valeur puis cliquez sur Enregistrer.':
		'Enter the new value, then click Save.',
	'Déjà enregistrée. Cliquez sur « Changer » pour la remplacer.':
		'Already saved. Click “Change” to replace it.',
	"Le réglage du décor n'a pas pu être enregistré": 'The decoration setting could not be saved',
	'Masqué pour vous, sur tous vos appareils.': 'Hidden for you, on all your devices.',
	'Un ornement discret dans le coin des pages, les jours de fête.':
		'A discreet decoration in the corner of the pages, on festive days.',
	'{nom} aujourd’hui : regardez en haut à droite de la page.':
		'{nom} today: look at the top right of the page.',
	'{nom} jusqu’au {date} : regardez en haut à droite de la page.':
		'{nom} until {date}: look at the top right of the page.',
	'Prochain : {nom}.': 'Next: {nom}.',
	'Prochain : {nom}, le {date}.': 'Next: {nom}, on {date}.',
	'Prochain : {nom}, à partir du {date}.': 'Next: {nom}, from {date}.',
	'Décor des jours de fête': 'Festive day decorations',
	Apparence: 'Appearance',
	Thème: 'Theme',
	'Ce choix vaut pour cet appareil : il est retenu par votre navigateur, pas par votre compte.':
		'This choice applies to this device: it is remembered by your browser, not by your account.',
	'Vos droits (RGPD)': 'Your rights (GDPR)',
	'Démonstration.': 'Demo.',
	"Ce que vous écrivez ici est visible des autres visiteurs : n'y mettez aucune donnée personnelle réelle.":
		'What you write here is visible to other visitors: do not enter any real personal data.',
	'Indisponible en démonstration.': 'Not available in the demo.',
	"Ces réglages se lisent, mais ne s'enregistrent ni ne s'essaient : rien ne part de la démo.":
		'These settings can be viewed, but not saved or tested: nothing is sent from the demo.',
	'Ce service est activé.': 'This service is on.',
	'Ce service est coupé : ses réglages restent enregistrés et peuvent se tester.':
		'This service is off: its settings remain saved and can be tested.',
	'Il s’active et se coupe dans': 'It is turned on and off in',
	Services: 'Services',
	Lot: 'Unit',
	Lots: 'Units',
	'N° {numero}': 'No. {numero}',
	'{superficie} m²': '{superficie} m²',
	'Rôle(s)': 'Role(s)',
	'Statut du compte': 'Account status',
	Actif: 'Active',
	Inactif: 'Inactive',
	'Membre depuis': 'Member since',
	'Dernière connexion': 'Last sign-in',
	'« {nom} » est appairée : la TV reçoit son accès dans quelques secondes.':
		'“{nom}” is paired: the TV will receive its access in a few seconds.',
	'Retirer cette TV': 'Remove this TV',
	"« {nom} » cessera aussitôt d'afficher vos alertes, le Fil et la Communauté. Pour la remettre en service, il faudra l'appairer de nouveau.":
		'“{nom}” will immediately stop showing your alerts, the Feed and the Community. To use it again, you will need to pair it again.',
	Retirer: 'Remove',
	'TV retirée': 'TV removed',
	'Mes TV': 'My TVs',
	"Votre Apple TV affiche vos alertes, le Fil et la Communauté, tels que vous les voyez dans CoproFirst. Elle ne peut rien modifier, et reste en service tant qu'elle s'allume au moins une fois par mois.":
		'Your Apple TV shows your alerts, the Feed and the Community, as you see them in CoproFirst. It cannot change anything, and stays active as long as it is switched on at least once a month.',
	'Appairer une TV': 'Pair a TV',
	"Sur votre Apple TV, ouvrez l'application CoproFirst : elle affiche un code de huit lettres, valable dix minutes. Saisissez-le ici.":
		'On your Apple TV, open the CoproFirst app: it shows an eight-letter code, valid for ten minutes. Enter it here.',
	'Code affiché par la TV': 'Code shown on the TV',
	'Nom de la TV': 'TV name',
	Salon: 'Living room',
	"Toute personne devant l'écran verra ce que vous voyez. N'appairez que la TV que vous avez sous les yeux : un code transmis par quelqu'un d'autre lui ouvrirait votre compte en lecture.":
		'Anyone in front of the screen will see what you see. Only pair the TV in front of you: a code passed on by someone else would give them read access to your account.',
	'Aucune TV appairée pour le moment.': 'No TV paired yet.',
	'Dernière lecture : {date}': 'Last viewed: {date}',
	'Aucune lecture pour le moment': 'Not viewed yet',
	'appairée le {date}': 'paired on {date}',
	'Retirer la TV {nom}': 'Remove the TV {nom}',
	'Configuration SMTP enregistrée.': 'SMTP settings saved.',
	'E-mail de test envoyé à {adresse}': 'Test email sent to {adresse}',
	"Échec de l'envoi": 'Sending failed',
	'Configuration SMTP (notifications e-mail)': 'SMTP settings (email notifications)',
	'Serveur d’envoi': 'Outgoing server',
	"Activer l'envoi d'e-mails": 'Enable sending emails',
	'Si activé, les notifications (réinitialisation de mot de passe, etc.) seront envoyées par e-mail.':
		'If enabled, notifications (password reset, etc.) will be sent by email.',
	'Serveur SMTP': 'SMTP server',
	Port: 'Port',
	'Adresse expéditeur{tiret}messages SANS réponse attendue':
		'Sender address{tiret}messages that expect NO reply',
	"Employée pour ce qui informe seulement : compte activé, changement d'état, nouveau document. C'est la seule adresse qui peut s'appeler « noreply ».":
		'Used for messages that only inform: account activated, status change, new document. It is the only address that can be called “noreply”.',
	'Adresse expéditeur{tiret}messages qui APPELLENT une réponse':
		'Sender address{tiret}messages that CALL FOR a reply',
	"Employée dès qu'on attend quelque chose du destinataire : affaire au syndic, relance, demande d'accès, annonce de hall. Une adresse qui s'annonce « ne répondez pas » décourage la réponse qu'on sollicite.":
		'Used whenever something is expected from the recipient: case sent to the managing agent, reminder, access request, lobby notice. An address that says “do not reply” discourages the reply being asked for.',
	Vide: 'Empty',
	" : tout part de l'adresse ci-dessus, comme avant.":
		': everything is sent from the address above, as before.',
	'Adresse des affaires{tiret}expédition ET réponses': 'Case address{tiret}sending AND replies',
	"Un courriel d'affaire (au syndic, au conseil) part de cette adresse, et la réponse y revient : elle se rattache à l'affaire par son numéro « Affaire #TK-… » dans l'objet. La boîte qui la reçoit doit être celle de la":
		'A case email (to the managing agent, to the council) is sent from this address, and the reply comes back to it: it is linked to the case by its number “Affaire #TK-…” in the subject. The mailbox that receives it must be the one set in',
	'Réception des réponses': 'Reply collection',
	'ci-dessous (un alias qui y aboutit convient).': 'below (an alias that delivers to it will do).',
	" : l'adresse des messages qui appellent une réponse.":
		': the address for messages that call for a reply.',
	'Nom expéditeur': 'Sender name',
	"Nom d'utilisateur SMTP": 'SMTP username',
	"Laisser vide si le serveur ne requiert pas d'authentification.":
		'Leave empty if the server does not require authentication.',
	'Mot de passe SMTP': 'SMTP password',
	'Nouveau mot de passe SMTP': 'New SMTP password',
	'Requis si le serveur exige une authentification.':
		'Required if the server requires authentication.',
	'STARTTLS et SSL/TLS sont mutuellement exclusifs. Décocher les deux pour connexion non chiffrée.':
		'STARTTLS and SSL/TLS are mutually exclusive. Untick both for an unencrypted connection.',
	'Tester la configuration': 'Test the settings',
	'Envoi...': 'Sending...',
	'📨 Envoyer un e-mail de test': '📨 Send a test email',
	'Envoie un e-mail de test avec la configuration SMTP actuellement enregistrée en base,':
		'Sends a test email with the SMTP settings currently saved in the database,',
	"depuis chacune des deux adresses d'expédition": 'from each of the two sender addresses',
	"celle qui n'attend pas de réponse et celle qui en attend une. Un serveur peut accepter l'une et refuser l'autre, surtout si la seconde est un":
		'the one that expects no reply and the one that expects one. A server may accept one and refuse the other, especially if the second is an',
	alias: 'alias',
	' : il faut recevoir les deux messages.': ': both messages must arrive.',
	'Messages relevés': 'Collected messages',
	'Ce que la relève a fait de chaque message{tiret}ajouté à une affaire, refusé ou ignoré, et pourquoi{tiret}se lit dans':
		'What the collection did with each message{tiret}added to a case, refused or ignored, and why{tiret}can be read in',
	'Espace CS › Courriels affaires': 'Council area › Case emails',
	'Le nombre de messages affichés se règle ci-dessus.':
		'The number of messages shown is set above.',
	'Signature des e-mails': 'Email signature',
	'Texte ajouté automatiquement en bas de chaque e-mail envoyé par la plateforme.':
		'Text added automatically at the bottom of every email sent by the platform.',
	'Vous voyez de nouveau ce que publie {nom}': 'You can see what {nom} posts again',
	'Personnes masquées': 'Hidden people',
	'Vous ne voyez plus les annonces, les réponses ni les messages dans les affaires de ces personnes. Elles n’en sont pas averties, et rien n’est supprimé.':
		'You no longer see these people’s ads, replies or messages in cases. They are not told, and nothing is deleted.',
	'Personne n’est masqué': 'Nobody is hidden',
	'Le geste « Masquer ce que publie… » se trouve sur une annonce, une réponse ou un message.':
		'The “Hide what … posts” action is on an ad, a reply or a message.',
	'depuis le {date}': 'since {date}',
	'Ne plus masquer {nom}': 'Stop hiding {nom}',
	'Ne plus masquer': 'Stop hiding',
	"Ce que j'affiche": 'What I see',
	"N'afficher que les contenus de mon ou mes bâtiments": 'Only show content from my block(s)',
	'Décochée, vous voyez les actualités de toute la copropriété, sauf celles marquées confidentielles ; cochée, vous ne voyez que celles de votre bâtiment.':
		'Unticked, you see the news of the whole co-owned building, except news marked confidential; ticked, you only see news from your block.',
	'De mon ou mes bâtiments': 'From my block(s)',
	'Des autres bâtiments': 'From the other blocks',
	'réglage par défaut': 'default setting',
	'Ce qui concerne votre compte{tiret}validation, rôle, demande traitée{tiret}vous parvient toujours.':
		'Anything about your account{tiret}approval, role, request processed{tiret}always reaches you.',
	"Les réglages marqués « par défaut » n'ont jamais été modifiés : enregistrez pour en faire votre choix.":
		'Settings marked “default” have never been changed: save to make them your choice.',
	'Demande de suppression envoyée. Un accusé de réception vous est adressé.':
		'Deletion request sent. An acknowledgement of receipt is on its way to you.',
	'Demande de suppression retirée : votre compte est conservé.':
		'Deletion request withdrawn: your account is kept.',
	'Supprimer mon compte': 'Delete my account',
	'Impossible de lire l’état de votre demande : {erreur}':
		'Unable to read the status of your request: {erreur}',
	'Demande de suppression envoyée le': 'Deletion request sent on',
	'L’administration de la résidence la traite sous {n} jours au plus.':
		'The residence administration processes it within {n} days at most.',
	'Retirer ma demande': 'Withdraw my request',
	'Vous pouvez demander la suppression de votre compte ; l’administration de la résidence la traite sous {n} jours au plus.':
		'You can request the deletion of your account; the residence administration processes it within {n} days at most.',
	'Demander la suppression de mon compte': 'Request the deletion of my account',
	'Votre mot de passe, pour confirmer': 'Your password, to confirm',
	'Motif (facultatif)': 'Reason (optional)',
	'Confirmer la demande': 'Confirm the request',
	'Collecte de statistiques désactivée.': 'Statistics collection turned off.',
	'Collecte de statistiques réactivée.': 'Statistics collection turned back on.',
	'Erreur lors de la mise à jour.': 'Error while updating.',
	'Refuser la collecte de statistiques de navigation':
		'Refuse the collection of browsing statistics',
	"Ces statistiques anonymisées permettent au gestionnaire d'identifier les fonctionnalités les plus utilisées, de détecter d'éventuels problèmes de navigation et d'orienter les améliorations futures vers ce qui vous est réellement utile au quotidien. Elles ne contiennent aucune donnée personnelle sensible et ne sont jamais partagées avec des tiers. En les désactivant, vous nous privez d'informations précieuses pour vous offrir une meilleure expérience.":
		'These anonymised statistics let the site manager identify the most used features, detect any browsing problems and steer future improvements towards what is really useful to you day to day. They contain no sensitive personal data and are never shared with third parties. By turning them off, you deprive us of valuable information for giving you a better experience.',
	'Export téléchargé.': 'Export downloaded.',
	"Erreur lors de l'export.": 'Error during export.',
	'Exporter mes données de navigation': 'Export my browsing data',
	'Effacer mes données de navigation': 'Erase my browsing data',
	'Confirmer ?': 'Confirm?',
	'Données de navigation effacées.': 'Browsing data erased.',
	'Erreur lors de la suppression.': 'Error while deleting.',
	'Oui, effacer': 'Yes, erase',
	'Un lien de confirmation a été envoyé à {adresse}. L’adresse actuelle reste celle du compte jusqu’à ce que son titulaire clique dessus.':
		'A confirmation link has been sent to {adresse}. The current address remains the account’s address until its holder clicks it.',
	'Un lien de confirmation a été envoyé à {adresse}. Votre adresse actuelle reste celle du compte jusqu’à ce que vous cliquiez dessus.':
		'A confirmation link has been sent to {adresse}. Your current address remains the account’s address until you click it.',
	'Masquer ce que publie {nom} ?': 'Hide what {nom} posts?',
	'Vous ne verrez plus ses annonces, ses réponses ni ses messages dans les affaires. Rien n’est supprimé, et cette personne n’en est pas avertie. Vous pourrez revenir sur ce choix dans votre profil.':
		'You will no longer see their ads, replies or messages in cases. Nothing is deleted, and this person is not told. You can undo this choice in your profile.',
	Masquer: 'Hide',
	'Ce que publie {nom} est masqué pour vous': 'What {nom} posts is now hidden for you',
	Erreur: 'Error',
	'Toutes les notifications marquées comme lues': 'All notifications marked as read',
	'La notification lue': 'The read notification',
	'Les {n} notifications lues': 'The {n} read notifications',
	'Notifications lues supprimées': 'Read notifications deleted',
	'Cette notification': 'This notification',
	'Erreur lors de la suppression': 'Error while deleting',
	"Aujourd'hui": 'Today',
	'Plus anciennes': 'Older',
	'Tableau de bord': 'Dashboard',
	'{n} non lue': '{n} unread',
	'{n} non lues': '{n} unread',
	'Tout marquer lu': 'Mark all as read',
	'Supprimer les lues': 'Delete read ones',
	'Impossible d’afficher vos notifications': 'Unable to show your notifications',
	'Aucune notification': 'No notifications',
	'Vous êtes à jour !': 'You’re all caught up!',
	Urgent: 'Urgent',
	'Marquer lu': 'Mark as read',
	'Supprimer cette notification': 'Delete this notification',
	'Profil mis à jour': 'Profile updated',
	'Photo de profil mise à jour': 'Profile photo updated',
	'Erreur upload': 'Upload error',
	'Préférences enregistrées': 'Preferences saved',
	"Erreur lors de l'enregistrement": 'Error while saving',
	"Sélectionnez au moins un changement (profil d'utilisateur ou bâtiment)":
		'Select at least one change (user profile or block)',
	'Demande envoyée au conseil syndical': "Request sent to the co-owners' council",
	"Vos lots, la liste des bâtiments et l'historique de vos demandes peuvent être absents de cet écran.":
		'Your units, the list of blocks and the history of your requests may be missing from this screen.',
	'Informations personnelles': 'Personal information',
	'Changer la photo': 'Change photo',
	Nom: 'Surname',
	'Ex : Agence Dupont, Cabinet ABC…': 'E.g. Dupont Agency, ABC Firm…',
	'Ex : Gestionnaire, Mandataire…': 'E.g. Property manager, letting agent…',
	'Résidence & statut': 'Residence & status',
	'Demande en attente': 'Pending request',
	'changement de type vers « {type} »': 'change of type to “{type}”',
	'déménagement vers {batiment}': 'move to {batiment}',
	'✏️ Demander une modification (profil / bâtiment)': '✏️ Request a change (profile / block)',
	"Les modifications du profil d'utilisateur et du bâtiment sont soumises à validation du conseil syndical.":
		"Changes to the user profile and block must be approved by the co-owners' council.",
	Inchangé: 'Unchanged',
	"Nouveau profil d'utilisateur": 'New user profile',
	'Bâtiment souhaité': 'Requested block',
	'Bât. {numero}': 'Block {numero}',
	'Motif / justification': 'Reason / justification',
	'Expliquez brièvement…': 'Explain briefly…',
	'Envoyer la demande': 'Send the request',
	'Compte technique': 'Technical account',
	'En attente': 'Pending',
	Approuvée: 'Approved',
	Rejetée: 'Rejected',
	Automatique: 'Automatic',
	'Suit le réglage de l’appareil': 'Follows the device setting',
	Clair: 'Light',
	'Toujours clair': 'Always light',
	Sombre: 'Dark',
	'Toujours sombre': 'Always dark',
	'Nouvel an': 'New Year',
	'Saint-Valentin': 'Valentine’s Day',
	'1er avril': '1 April',
	Pâques: 'Easter',
	'Fête de la musique': 'Music Day',
	'14 juillet': '14 July',
	Halloween: 'Halloween',
	Noël: 'Christmas',
	'Notifications par e-mail': 'Email notifications',
	"Notifications dans l'application": 'In-app notifications',
};
