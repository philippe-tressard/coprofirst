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
	'Indisponible en démonstration.': 'Not available in the demo.',
	'Ce service est activé.': 'This service is on.',
	'Ce service est coupé : ses réglages restent enregistrés et peuvent se tester.':
		'This service is off: its settings remain saved and can be tested.',
	'Rôle(s)': 'Role(s)',
	'Statut du compte': 'Account status',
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
	'Adresse expéditeur{tiret}messages SANS réponse attendue':
		'Sender address{tiret}messages that expect NO reply',
	"Employée pour ce qui informe seulement : compte activé, changement d'état, nouveau document. C'est la seule adresse qui peut s'appeler « noreply ».":
		'Used for messages that only inform: account activated, status change, new document. It is the only address that can be called “noreply”.',
	'Adresse expéditeur{tiret}messages qui APPELLENT une réponse':
		'Sender address{tiret}messages that CALL FOR a reply',
	"Employée dès qu'on attend quelque chose du destinataire : dossier au syndic, relance, demande d'accès, annonce de hall. Une adresse qui s'annonce « ne répondez pas » décourage la réponse qu'on sollicite.":
		'Used whenever something is expected from the recipient: case sent to the managing agent, reminder, access request, hall notice. An address that says “do not reply” discourages the reply being asked for.',
	Vide: 'Empty',
	"{vide} : tout part de l'adresse ci-dessus, comme avant.":
		'{vide}: everything is sent from the address above, as before.',
	'Adresse des dossiers{tiret}expédition ET réponses': 'Case address{tiret}sending AND replies',
	'Réception des réponses': 'Reply collection',
	"Un courriel de dossier (au syndic, au conseil) part de cette adresse, et la réponse y revient : elle se rattache au dossier par son numéro « Dossier #TK-… » dans l'objet. La boîte qui la reçoit doit être celle de la {reception} ci-dessous (un alias qui y aboutit convient). {vide} : l'adresse des messages qui appellent une réponse.":
		"A case email (to the managing agent, to the co-owners' council) is sent from this address, and the reply comes back to it: it is linked to the case by its number “Affaire #TK-…” in the subject. The mailbox that receives it must be the one set in {reception} below (an alias that delivers to it will do). {vide}: the address for messages that call for a reply.",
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
	"depuis chacune des deux adresses d'expédition": 'from each of the two sender addresses',
	alias: 'alias',
	"celle qui n'attend pas de réponse et celle qui en attend une. Un serveur peut accepter l'une et refuser l'autre, surtout si la seconde est un {alias} : il faut recevoir les deux messages.":
		'the one that expects no reply and the one that expects one. A server may accept one and refuse the other, especially if the second is an {alias}: both messages must arrive.',
	'Messages relevés': 'Collected messages',
	'Espace CS › Courriels dossiers': "Co-owners' council area › Case emails",
	'Le nombre de messages affichés se règle ci-dessus.':
		'The number of messages shown is set above.',
	'Signature des e-mails': 'Email signature',
	'Texte ajouté automatiquement en bas de chaque e-mail envoyé par la plateforme.':
		'Text added automatically at the bottom of every email sent by the platform.',
	'Vous voyez de nouveau ce que publie {nom}': 'You can see what {nom} posts again',
	'Personnes masquées': 'Hidden people',
	'Vous ne voyez plus les annonces, les réponses ni les messages dans les dossiers de ces personnes. Elles n’en sont pas averties, et rien n’est supprimé.':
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
	'De mon ou mes bâtiments, et tous les documents publiés':
		'From my block(s), and all published documents',
	'Des autres bâtiments': 'From the other blocks',
	'réglage par défaut': 'default setting',
	'Ce qui concerne votre compte{tiret}validation, rôle{tiret}vous parvient toujours. La réponse à une demande de badge arrive toujours dans l’application ; son e-mail suit la première case des notifications par e-mail.':
		'Anything about your account{tiret}approval, role{tiret}always reaches you. The answer to an access fob request always arrives in the app; its email follows the first box under “Email notifications”.',
	"Les réglages marqués « par défaut » n'ont jamais été modifiés : enregistrez pour en faire votre choix.":
		'Settings marked “default” have never been changed: save to make them your choice.',
	'Votre compte a été supprimé.': 'Your account has been deleted.',
	'Démonstration : le compte est conservé.': 'Demo: the account is kept.',
	'Demande de suppression retirée : votre compte est conservé.':
		'Deletion request withdrawn: your account is kept.',
	'Supprimer mon compte': 'Delete my account',
	'Impossible de lire l’état de votre demande : {erreur}':
		'Unable to read the status of your request: {erreur}',
	'Demande de suppression envoyée le {date}.': 'Deletion request sent on {date}.',
	'L’administration de la résidence la traite sous {n} jours au plus.':
		'The residence administration processes it within {n} days at most.',
	'Retirer ma demande': 'Withdraw my request',
	'La suppression est prise en compte immédiatement, sans retour arrière.':
		'Deletion takes effect immediately and cannot be undone.',
	'Raison (facultatif)': 'Reason (optional)',
	'La raison et le commentaire sont transmis au gestionnaire du site, sans votre nom.':
		'The reason and comment are passed on to the website administrator, without your name.',
	'Votre mot de passe, pour confirmer': 'Your password, to confirm',
	'Supprimer définitivement mon compte': 'Permanently delete my account',
	//  Textes JURIDIQUES (#4203) : acceptés au mot près, le français fait foi.
	"Conformément au RGPD, vous pouvez exercer vos droits d'accès, de rectification, d'effacement, de limitation et d'opposition, et votre droit à la portabilité des données traitées avec votre consentement, en écrivant au responsable du traitement à l'adresse indiquée dans la {politique}. Votre accord pour publier un avis se retire à tout moment depuis l'onglet Avis. En cas de litige, vous pouvez saisir la CNIL.":
		'Under the GDPR, you can exercise your rights of access, rectification, erasure, restriction and objection, and your right to the portability of the data processed with your consent, by writing to the data controller at the address given in the {politique}. You can withdraw your consent to the publication of a review at any time from the Feedback tab. In the event of a dispute, you can lodge a complaint with the CNIL (the French data protection authority).',
	'Cette traduction de courtoisie est donnée pour information : la version française fait foi.':
		'This courtesy translation is provided for information only: the French version is the authoritative one.',
	//  L'accord à la mesure d'audience (#4226), à la connexion et au profil.
	'Mesure d’audience': 'Audience measurement',
	'Votre accord aide à voir ce qui sert vraiment et à améliorer le site. Sans ces informations, ce sera plus difficile. Vous restez libre de votre réponse.':
		'Your agreement helps show what is really used and improve the site. Without this information, that will be harder. The choice is entirely yours.',
	"Acceptez-vous que les pages que vous ouvrez soient rattachées à votre compte ? L'administration du site voit alors qui utilise le site et quels comptes ne viennent plus. Ces données restent sur le site et ne sont jamais partagées avec des tiers.":
		"Do you agree to the pages you open being linked to your account? The site's administration then sees who uses the site and which accounts no longer visit. This data stays on the site and is never shared with third parties.",
	'Si vous répondez « Non », vos visites sont seulement comptées, sans votre nom, et ce qui était rattaché à votre compte est effacé. Vous pouvez changer d’avis dans votre profil.':
		'If you answer “No”, your visits are only counted, without your name, and what was linked to your account is erased. You can change your mind in your profile.',
	'Votre réponse': 'Your answer',
	'Oui, avec mon nom': 'Yes, with my name',
	'Non, anonyme': 'No, anonymously',
	'La mesure d’audience change : avec « Non », vos visites sont désormais comptées de façon anonyme. Merci de répondre à nouveau.':
		'Audience measurement is changing: with “No”, your visits are now counted anonymously. Please answer again.',
	'Votre accord est enregistré.': 'Your agreement has been saved.',
	'C’est noté : vos visites sont comptées sans votre nom, et vos données de navigation sont effacées.':
		'Noted: your visits are counted without your name, and your browsing data has been erased.',
	"Les erreurs, les durées d'affichage et les formulaires ouverts ou envoyés sont comptés sans lien avec votre compte.":
		'Errors, display times and forms opened or sent are counted without being linked to your account.',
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
	'Vous ne verrez plus ses annonces, ses réponses ni ses messages dans les dossiers. Rien n’est supprimé, et cette personne n’en est pas avertie. Vous pourrez revenir sur ce choix dans votre profil.':
		'You will no longer see their ads, replies or messages in cases. Nothing is deleted, and this person is not told. You can undo this choice in your profile.',
	'Ce que publie {nom} est masqué pour vous': 'What {nom} posts is now hidden for you',
	Erreur: 'Error',
	'Toutes les notifications marquées comme lues': 'All notifications marked as read',
	'La notification lue': 'The read notification',
	'Les {n} notifications lues': 'The {n} read notifications',
	'Notifications lues supprimées': 'Read notifications deleted',
	'Cette notification': 'This notification',
	'Plus anciennes': 'Older',
	'{n} non lue': '{n} unread',
	'{n} non lues': '{n} unread',
	'Tout marquer lu': 'Mark all as read',
	'Supprimer les lues': 'Delete read ones',
	'Impossible d’afficher vos notifications': 'Unable to show your notifications',
	'Aucune notification': 'No notifications',
	'Vous êtes à jour !': 'You’re all caught up!',
	'Marquer lu': 'Mark as read',
	'Supprimer cette notification': 'Delete this notification',
	'Profil mis à jour': 'Profile updated',
	'Photo de profil mise à jour': 'Profile photo updated',
	'Photo de profil retirée': 'Profile photo removed',
	'Préférences enregistrées': 'Preferences saved',
	"Erreur lors de l'enregistrement": 'Error while saving',
	"Sélectionnez au moins un changement (profil d'utilisateur ou bâtiment)":
		'Select at least one change (user profile or block)',
	'Informations personnelles': 'Personal information',
	'Ex : Agence Dupont, Cabinet ABC…': 'E.g. Dupont Agency, ABC Firm…',
	'Ex : Gestionnaire, Mandataire…': 'E.g. Property manager, letting agent…',
	'Résidence & statut': 'Residence & status',
	'Demande en attente': 'Pending request',
	//  La ponctuation qui suit : le français met une espace avant « : », l'anglais non.
	'{titre} :': '{titre}:',
	'changement de type vers « {type} »': 'change of type to “{type}”',
	'déménagement vers {batiment}': 'move to {batiment}',
	'✏️ Demander une modification (profil / bâtiment)': '✏️ Request a change (profile / block)',
	"Les modifications du profil d'utilisateur et du bâtiment sont soumises à validation du conseil syndical.":
		"Changes to the user profile and block must be approved by the co-owners' council.",
	Inchangé: 'Unchanged',
	"Nouveau profil d'utilisateur": 'New user profile',
	'Bâtiment souhaité': 'Requested block',
	'Motif / justification': 'Reason / justification',
	'Expliquez brièvement…': 'Explain briefly…',
	'Envoyer la demande': 'Send the request',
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
	'— Le conseil syndical de la résidence': "— The residence's co-owners' council",
	"Actions d'accueil envoyées (bienvenue, consignes, demandes syndic/CS).":
		"Welcome actions sent (welcome, instructions, managing agent/co-owners' council requests).",
	"{titre} Ce que vous écrivez ici est visible des autres visiteurs : n'y mettez aucune donnée personnelle réelle.":
		'{titre} What you write here is visible to other visitors: do not enter any real personal data.',
	"{titre} Ces réglages se lisent, mais ne s'enregistrent ni ne s'essaient : rien ne part de la démo.":
		'{titre} These settings can be viewed, but not saved or tested: nothing is sent from the demo.',
	'Envoie un e-mail de test avec la configuration SMTP actuellement enregistrée en base, {adresses}':
		'Sends a test email with the SMTP settings currently saved in the database, {adresses}',
	'Ce que la relève a fait de chaque message{tiret}ajouté à un dossier, refusé ou ignoré, et pourquoi{tiret}se lit dans {journal}.':
		'What the collection did with each message{tiret}added to a case, refused or ignored, and why{tiret}can be read in {journal}.',
	'Il s’active et se coupe dans {services}.': 'It is turned on and off in {services}.',
	//  Profil › Passkeys (#3775).
	Passkeys: 'Passkeys',
	'Une passkey vous connecte par le geste de votre appareil — empreinte, visage ou code — sans saisir votre mot de passe. Elle s’ajoute à votre mot de passe, qui reste valable : rien ne vous oblige à en créer une.':
		'A passkey signs you in with your device’s own gesture — fingerprint, face or code — without typing your password. It comes on top of your password, which still works: nothing requires you to create one.',
	'Ajouter une passkey': 'Add a passkey',
	'Votre compte d’administrateur se connecte avec une passkey. Gardez-en au moins une ; une seconde, sur un autre appareil, vous évite de dépendre d’un seul.':
		'Your administrator account signs in with a passkey. Keep at least one; a second one, on another device, saves you from relying on a single one.',
	'Ce navigateur ne propose pas les passkeys à cette adresse : pour en ajouter une, ouvrez le site en HTTPS depuis un navigateur récent.':
		'This browser does not offer passkeys at this address: to add one, open the site over HTTPS in a recent browser.',
	'Votre mot de passe est redemandé, puis votre appareil vous propose de créer la passkey. Un courriel vous confirme l’ajout.':
		'Your password is asked again, then your device offers to create the passkey. An email confirms the addition.',
	'Nom de la passkey': 'Passkey name',
	'Gestionnaire de mon téléphone': 'My phone’s password manager',
	'Une étiquette pour la reconnaître dans la liste : elle ne choisit pas où la passkey est rangée.':
		'A label to recognise it in the list: it does not choose where the passkey is stored.',
	'Comment ça marche ?': 'How does it work?',
	'Où est-elle rangée ?': 'Where is it stored?',
	'Dans le gestionnaire de mots de passe de votre appareil : celui d’Apple, de Google, de Windows, ou un autre que vous avez installé. À l’ajout, une fenêtre de l’appareil vous propose lequel : prenez celui que vous utilisez déjà.':
		'In your device’s password manager: Apple’s, Google’s, Windows’s, or another one you have installed. When you add it, a window on the device offers you which one: pick the one you already use.',
	'Marche-t-elle sur mes autres appareils ?': 'Does it work on my other devices?',
	'Oui, si ce gestionnaire se synchronise avec eux. Sinon, un ordinateur peut afficher à la connexion un QR code à scanner avec votre téléphone ; vous pouvez ensuite y ajouter une autre passkey.':
		'Yes, if that manager syncs with them. Otherwise, a computer can show a QR code at sign-in for you to scan with your phone; you can then add another passkey there.',
	'Comment me connecter ensuite ?': 'How do I sign in afterwards?',
	'Sur la page de connexion, choisissez « {bouton} » : vous n’avez ni adresse ni mot de passe à saisir.':
		'On the sign-in page, choose “{bouton}”: there is no address or password to type.',
	'L’ajout s’est interrompu ?': 'Was adding it interrupted?',
	'Si la passkey n’est pas dans la liste de cet écran, le site ne la connaît pas : elle ne vous connectera pas, même si votre appareil la propose. Recommencez l’ajout.':
		'If the passkey is not in the list on this screen, the site does not know it: it will not sign you in, even if your device offers it. Start adding it again.',
	'Et si je perds un appareil ?': 'What if I lose a device?',
	'Connectez-vous avec une autre passkey et retirez ici celle de l’appareil perdu. Si vous n’en avez pas d’autre, saisissez votre adresse et votre mot de passe sur la page de connexion, puis choisissez « {bouton} » : le lien reçu par courriel retire toutes vos passkeys, et vous en créez une nouvelle.':
		'Sign in with another passkey and remove the lost device’s passkey here. If you have no other, enter your address and password on the sign-in page, then choose “{bouton}”: the link you receive by email removes all your passkeys, and you create a new one.',
	'Connectez-vous avec votre mot de passe, puis retirez ici la passkey de cet appareil : elle ne vous connectera plus, d’aucun appareil.':
		'Sign in with your password, then remove that device’s passkey here: it will no longer sign you in, from any device.',
	'N’ajoutez une passkey que sur un appareil qui est le vôtre : qui le déverrouille entre dans votre compte.':
		'Only add a passkey on a device that is yours: whoever unlocks it gets into your account.',
	'« {nom} » est enregistrée : elle vous connecte dès maintenant.':
		'“{nom}” is saved: it signs you in from now on.',
	'Le geste a été annulé sur l’appareil : aucune passkey n’a été utilisée.':
		'The gesture was cancelled on the device: no passkey was used.',
	'Cet appareil porte déjà une passkey de ce compte.':
		'This device already holds a passkey for this account.',
	'Ce navigateur refuse les passkeys à cette adresse : ouvrez le site à son adresse habituelle.':
		'This browser refuses passkeys at this address: open the site at its usual address.',
	'Retirer cette passkey': 'Remove this passkey',
	'« {nom} » ne vous connectera plus. Vos autres appareils seront déconnectés, et vos TV et montres devront être appairées de nouveau. Votre mot de passe reste valable.':
		'“{nom}” will no longer sign you in. Your other devices will be signed out, and your TVs and watches will have to be paired again. Your password still works.',
	'Passkey retirée': 'Passkey removed',
	'Aucune passkey pour le moment.': 'No passkey yet.',
	'Dernière connexion : {date}': 'Last sign-in: {date}',
	'Pas encore utilisée': 'Not used yet',
	'ajoutée le {date}': 'added on {date}',
	'Retirer la passkey {nom}': 'Remove the passkey {nom}',
	//  Profil › Google et Apple (#3775).
	'Google et Apple': 'Google and Apple',
	'Liez votre compte Google ou Apple pour vous connecter sans saisir de mot de passe. C’est facultatif : votre mot de passe, si vous en avez un, reste valable.':
		'Link your Google or Apple account to sign in without typing a password. It is optional: your password, if you have one, still works.',
	'Lier un compte': 'Link an account',
	'Lier mon compte {nom}': 'Link my {nom} account',
	'Aucun compte lié pour le moment.': 'No linked account yet.',
	'Pas encore utilisé': 'Not used yet',
	'lié le {date}': 'linked on {date}',
	'Retirer le lien avec {nom}': 'Remove the link with {nom}',
	'Lien retiré': 'Link removed',
	'{nom} ne vous connectera plus à ce site. Vos autres appareils seront déconnectés, et vos TV et montres devront être appairées de nouveau.':
		'{nom} will no longer sign you in to this site. Your other devices will be signed out, and your TVs and watches will have to be paired again.',
	'Votre mot de passe est redemandé, puis la page du service s’ouvre pour confirmer. Un courriel vous prévient une fois le lien posé.':
		'Your password is asked again, then the service’s page opens to confirm. An email lets you know once the link is in place.',
	'Compte à lier': 'Account to link',
	'-- Choisissez --': '-- Choose --',
	//  Un compte sans mot de passe (#3775).
	'Choisir un mot de passe': 'Choose a password',
	'Votre compte n’a pas de mot de passe : vous en choisissez un par un lien reçu par courriel. Google ou Apple continuera de vous connecter.':
		'Your account has no password: choose one through a link sent by email. Google or Apple will keep signing you in.',
	'Recevoir le lien': 'Receive the link',
	'Un lien vient de partir à {adresse}. Il vous fait choisir votre mot de passe ; vous vous reconnecterez ensuite.':
		'A link has just been sent to {adresse}. It lets you choose your password; you will then sign in again.',
};
