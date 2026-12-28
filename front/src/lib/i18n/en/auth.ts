/**
 * Les écrans sans session, en anglais : connexion, inscription, mot de passe (#3299).
 * La clé est le libellé français ; les termes de copropriété viennent du glossaire
 * (`GET /glossaire`). Contrôle : `npm run lint:catalogue`.
 */
export const AUTH: Record<string, string> = {
	'Votre espace numérique de résidence': 'Your residence’s online space',
	'Erreur de connexion': 'Sign-in error',
	Connexion: 'Sign in',
	'Connexion…': 'Signing in…',
	'Se connecter': 'Sign in',
	'Se connecter avec une passkey': 'Sign in with a passkey',
	//  Google et Apple (#3775).
	'Continuer avec {nom}': 'Continue with {nom}',
	'La connexion a été interrompue. Vous pouvez recommencer.':
		'Sign-in was interrupted. You can try again.',
	'Votre compte {nom} n’est encore lié à aucun compte de ce site.':
		'Your {nom} account is not linked to any account on this site yet.',
	'Créer un compte avec {nom}': 'Create an account with {nom}',
	'Vous avez déjà un compte ici ? Connectez-vous comme d’habitude, puis liez {nom} depuis votre profil.':
		'Already have an account here? Sign in as usual, then link {nom} from your profile.',
	'J’ai déjà un compte': 'I already have an account',
	'Retour au profil': 'Back to profile',
	'{nom} est lié à votre compte.': '{nom} is linked to your account.',
	'Vous vous connecterez avec {nom} : aucun mot de passe à choisir.':
		'You will sign in with {nom}: no password to choose.',
	'Choisir plutôt un mot de passe': 'Choose a password instead',
	'Un lien vient de partir à votre adresse : il retire les passkeys de votre compte. Il est valable 30 minutes.':
		'A link has just been sent to your address: it removes the passkeys from your account. It is valid for 30 minutes.',
	'J’ai perdu l’appareil de ma passkey': 'I lost the device with my passkey',
	'Enregistrer votre passkey': 'Register your passkey',
	'Votre compte d’administrateur se connecte avec une passkey : le geste de votre appareil — empreinte, visage ou code. Enregistrez-la maintenant ; elle vous sera demandée à chaque connexion.':
		'Your administrator account signs in with a passkey: your device’s own gesture — fingerprint, face or code. Register it now; it will be asked for at every sign-in.',
	'Ce lien n’est plus valable : demandez-en un nouveau depuis la page de connexion.':
		'This link is no longer valid: request a new one from the sign-in page.',
	'Passkey perdue': 'Lost passkey',
	//  Après une réinitialisation (#4231).
	'Ce qui ouvre votre compte': 'What opens your account',
	'Votre mot de passe a été réinitialisé. Voici ce qui ouvre encore votre compte sans lui : gardez ce que vous reconnaissez, retirez le reste.':
		'Your password has been reset. The following can still open your account without it: keep what you recognise, remove the rest.',
	'Passkey « {nom} »': 'Passkey “{nom}”',
	'Compte {nom}': '{nom} account',
	'Retirer une ligne déconnecte vos autres appareils ; vos TV et montres devront être appairées de nouveau.':
		'Removing a line signs out your other devices; your TVs and watches will need to be paired again.',
	'Votre nouveau mot de passe': 'Your new password',
	'Vos réponses sont enregistrées.': 'Your answers have been saved.',
	'Les passkeys de votre compte sont retirées, et ses sessions fermées. Connectez-vous avec votre mot de passe : une nouvelle passkey vous sera demandée.':
		'Your account’s passkeys have been removed and its sessions closed. Sign in with your password: you will be asked for a new passkey.',
	'Ce bouton retire toutes les passkeys de votre compte d’administrateur et ferme ses sessions ouvertes. Vous enregistrerez ensuite une nouvelle passkey sur l’appareil que vous avez en main.':
		'This button removes all the passkeys from your administrator account and closes its open sessions. You will then register a new passkey on the device you have in hand.',
	//  Se connecter à l'app par le navigateur (#3905).
	'Connexion à l’app CoproFirst': 'Sign in to the CoproFirst app',
	'Ne continuez que si vous venez de le demander dans l’app.':
		'Only continue if you have just asked for this in the app.',
	'Continuer avec ma passkey': 'Continue with my passkey',
	'C’est fait. Revenez dans l’app pour continuer.': 'Done. Go back to the app to continue.',
	'Revenir dans l’app': 'Back to the app',
	'Cette page s’ouvre depuis l’app. Recommencez la connexion dans l’app.':
		'This page opens from the app. Start signing in again from the app.',
	'Ce navigateur ne sait pas présenter une passkey. Revenez dans l’app.':
		'This browser cannot use a passkey. Go back to the app.',
	'La demande a expiré. Recommencez la connexion dans l’app.':
		'The request has expired. Start signing in again from the app.',
	'Retrait…': 'Removing…',
	'Retirer mes passkeys': 'Remove my passkeys',
	'Un nouveau lien a été envoyé si un compte non vérifié existe pour cette adresse.':
		'A new link has been sent if an unverified account exists for this address.',
	'Envoi…': 'Sending…',
	'Renvoyer le lien de vérification': 'Resend the verification link',
	Email: 'Email',
	'Mot de passe': 'Password',
	'Mot de passe oublié ?': 'Forgot your password?',
	'Créer un compte': 'Create an account',
	'Politique de confidentialité': 'Privacy policy',
	'Ce serveur héberge plusieurs copropriétés. Indiquez la vôtre pour rejoindre son espace.':
		'This server hosts several co-owned buildings. Tell us yours to join its space.',
	'Code postal': 'Postcode',
	'Nom de la copropriété': 'Name of the co-owned building',
	'Recherche…': 'Searching…',
	Continuer: 'Continue',
	'Vous devez confirmer avoir lu la politique de confidentialité pour continuer.':
		'You must confirm that you have read the privacy policy to continue.',
	'Erreur lors de la création du compte': 'Error while creating the account',
	'Demande envoyée !': 'Request sent!',
	"Cliquez sur le lien dans l'e-mail pour confirmer votre adresse (valable 24h).":
		'Click the link in the email to confirm your address (valid for 24 hours).',
	'Après vérification, votre compte sera soumis à validation par le conseil syndical.':
		'Once verified, your account will be submitted to the co-owners’ council for approval.',
	'Retour à la connexion': 'Back to sign-in',
	'Le choix du bâtiment manque : rechargez la page avant de créer le compte.':
		'The block choice is missing: reload the page before creating the account.',
	Prénom: 'First name',
	NOM: 'SURNAME',
	Téléphone: 'Phone',
	"Profil d'utilisateur": 'User profile',
	'Copropriétaire résident': 'Resident co-owner',
	'Copropriétaire bailleur': 'Landlord co-owner',
	Locataire: 'Tenant',
	Syndic: 'Managing agent',
	Mandataire: 'Letting agent',
	'Aidant (proche)': 'Carer (relative)',
	Société: 'Company',
	'Cabinet de gestion, agence…': 'Management firm, agency…',
	Fonction: 'Job title',
	'Gestionnaire, Mandataire…': 'Property manager, letting agent…',
	'Nom du propriétaire': 'Owner’s name',
	'Nom du propriétaire bailleur': 'Name of the landlord',
	'Permet au conseil syndical de rattacher votre compte au bon lot.':
		'Lets the co-owners’ council link your account to the right unit.',
	'Copropriétaire aidé': 'Co-owner you help',
	'Permet au conseil syndical de rattacher votre compte au bon copropriétaire.':
		'Lets the co-owners’ council link your account to the right co-owner.',
	Bâtiment: 'Block',
	'-- Sélectionnez votre bâtiment --': '-- Select your block --',
	'Bâtiment {numero}': 'Block {numero}',
	Étage: 'Floor',
	'Ex. 3': 'E.g. 3',
	'0 = rez-de-chaussée, 2 = 2ème étage. Sert à vous situer auprès de vos voisins dans l’annonce de bienvenue publiée à votre arrivée ; votre e-mail et votre téléphone n’y figurent jamais.':
		'0 = ground floor, 2 = 2nd floor. Used to place you among your neighbours in the welcome announcement published when you arrive; your email and phone number never appear in it.',
	//  L'encadré RGPD, texte JURIDIQUE (#4203) : accepté au mot près, le français fait foi.
	'Responsable du traitement :': 'Data controller:',
	'{libelle} son nom et son adresse sont au point 1 de la politique de confidentialité.':
		'{libelle} the name and address are given in point 1 of the privacy policy.',
	'Finalité :': 'Purposes:',
	'{libelle} gestion de la copropriété, échanges entre les résidents et avec le conseil syndical, sécurité du site, mesure de son audience.':
		"{libelle} management of the co-owned building, communication between residents and with the co-owners' council, site security, audience measurement.",
	'Droit d’opposition :': 'Right to object:',
	'{libelle} vous pouvez à tout moment vous opposer aux traitements fondés sur l’intérêt légitime, pour une raison tenant à votre situation particulière ; la politique dit comment. Le rattachement de la mesure d’audience à votre compte se refuse depuis votre profil, sans raison à donner.':
		'{libelle} you can object at any time, on grounds relating to your particular situation, to processing based on legitimate interest; the policy says how. Linking the audience measurement to your account can be refused from your profile, without giving a reason.',
	'Vos autres droits :': 'Your other rights:',
	'{libelle} accès, rectification, effacement, limitation, portabilité, retrait du consentement, réclamation auprès de la CNIL. La politique dit comment les exercer, et qui lit vos données.':
		'{libelle} access, rectification, erasure, restriction, portability, withdrawal of consent, complaint to the CNIL (the French data protection authority). The policy says how to exercise them, and who reads your data.',
	'Base légale :': 'Legal basis:',
	'{libelle} intérêt légitime (art. 6-1-f du RGPD), détaillé dans la politique ; votre consentement, seulement pour publier votre avis sur l’application et pour rattacher la mesure d’audience à votre compte.':
		'{libelle} legitimate interest (Article 6(1)(f) of the GDPR), detailed in the policy; your consent, only to publish your review of the application and to link audience measurement to your account.',
	'Conservation :': 'Retention:',
	'{libelle} un compte resté {inactivite} ans sans connexion reçoit un avertissement par courriel, puis il est supprimé {preavis} jours plus tard s’il ne s’est pas reconnecté. Une inscription restée sans réponse est supprimée {attente} mois après la demande, un compte refusé {refus} jours après le refus. Vos contributions à la vie commune restent à la copropriété, votre nom d’auteur remplacé par « Ancien résident ». Ce que chacun a écrit n’est pas modifié : votre nom peut y rester, la politique donne des exemples. Vos petites annonces et votre avis sur l’application sont supprimés.':
		'{libelle} an account that remains {inactivite} years without logging in receives a warning by e-mail, then it is deleted {preavis} days later if it has not logged in again. A registration left unanswered is deleted {attente} months after the request, a refused account {refus} days after the refusal. Your contributions to community life remain with the co-owned building, your name as their author being replaced by “Previous resident”. What each person wrote is not changed: your name may remain in it; the policy gives examples. Your classified ads and your review of the application are deleted.',
	'Voir le détail': 'See the details',
	'Voir la politique complète': 'See the full policy',
	"J'ai lu la {politique}": 'I have read the {politique}',
	'politique de confidentialité': 'privacy policy',
	'Création…': 'Creating…',
	'Créer mon compte': 'Create my account',
	'Mot de passe oublié': 'Forgotten password',
	'Si un compte est associé à cet e-mail, un lien de réinitialisation vous a été envoyé.':
		'If an account is linked to this email, a reset link has been sent to you.',
	'Vérifiez votre boîte de réception (et les spams).': 'Check your inbox (and spam folder).',
	'Saisissez votre adresse e-mail et nous vous enverrons un lien pour réinitialiser votre mot de passe.':
		'Enter your email address and we will send you a link to reset your password.',
	'Adresse e-mail': 'Email address',
	'Envoyer le lien': 'Send the link',
	'Choisir votre mot de passe': 'Choose your password',
	'Le mot de passe avec lequel vous venez de vous connecter est temporaire. Saisissez-le, puis choisissez le vôtre pour accéder à votre espace.':
		'The password you just signed in with is temporary. Enter it, then choose your own to access your space.',
	'Se déconnecter': 'Sign out',
	'Lien invalide ou expiré. Faites une nouvelle demande.':
		'Invalid or expired link. Please make a new request.',
	'Une erreur est survenue. Réessayez.': 'Something went wrong. Please try again.',
	'Votre mot de passe a été modifié avec succès.': 'Your password has been changed.',
	'Ce lien est invalide ou a expiré.': 'This link is invalid or has expired.',
	'Nouvelle demande': 'New request',
	'Choisissez un nouveau mot de passe pour votre compte.':
		'Choose a new password for your account.',
	'Nouveau mot de passe': 'New password',
	'Confirmer le mot de passe': 'Confirm password',
	Annuler: 'Cancel',
	'Enregistrement…': 'Saving…',
	Enregistrer: 'Save',
	'Masquer le mot de passe': 'Hide password',
	'Afficher le mot de passe': 'Show password',
	'Verr. Maj. activée': 'Caps Lock is on',
	'votre mot de passe pourrait être incorrect.': 'your password may be wrong.',
	Fort: 'Strong',
	Moyen: 'Medium',
	//  Le moyen d'une réunion du conseil (sur place, visio…), tranché le 13/12/2026 (#3333) :
	//  le terme de l'API (« Unknown meeting method », `moyen_de_reunion_inconnu`).
	'Moyen|reunion': 'Meeting method',
	Faible: 'Weak',
	'{n} caractères minimum': 'At least {n} characters',
	'Le mot de passe ne doit pas dépasser {n} caractères.':
		'The password must not exceed {n} characters.',
	'Une lettre majuscule': 'One capital letter',
	'Un chiffre': 'One digit',
	'Un caractère spécial (@$!%*?&#._-+)': 'One special character (@$!%*?&#._-+)',
	'Force du mot de passe : {niveau}': 'Password strength: {niveau}',
	'Saisissez d’abord votre mot de passe actuel.': 'First enter your current password.',
	'Le nouveau mot de passe doit faire {n} caractères au minimum.':
		'The new password must be at least {n} characters long.',
	'Les deux saisies du nouveau mot de passe doivent être identiques.':
		'Both entries of the new password must match.',
	'Les mots de passe ne correspondent pas.': 'The passwords do not match.',
	'Mot de passe modifié': 'Password changed',
	'Modifier le mot de passe': 'Change password',
	'Il vous faut votre mot de passe actuel, puis le nouveau saisi deux fois.':
		'You need your current password, then the new one entered twice.',
	'Mot de passe actuel': 'Current password',
	Confirmation: 'Confirm new password',
	'Cette saisie diffère du nouveau mot de passe.': 'This entry differs from the new password.',
	'Modification…': 'Changing…',
	'Lien de vérification invalide.': 'Invalid verification link.',
	'Lien de vérification invalide ou expiré.': 'Invalid or expired verification link.',
	'Vérification e-mail': 'Email verification',
	'Vérification de l’adresse e-mail': 'Email address verification',
	'Vérification en cours…': 'Verifying…',
	'Pressez ce bouton pour confirmer que cette adresse e-mail est la vôtre.':
		'Press this button to confirm that this email address is yours.',
	'Confirmer mon adresse': 'Confirm my address',
	'Nouvelle adresse confirmée !': 'New address confirmed!',
	'C’est désormais avec elle que vous vous connectez, et elle qui reçoit les courriels du site.':
		'From now on you sign in with it, and it receives the site’s emails.',
	'Adresse e-mail vérifiée !': 'Email address verified!',
	'Votre adresse a été confirmée. Votre compte est maintenant en attente de validation par le conseil syndical.':
		'Your address has been confirmed. Your account is now awaiting approval by the co-owners’ council.',
	"Vous recevrez un e-mail dès qu'il sera activé.":
		'You will receive an email as soon as it is activated.',
	Renvoyer: 'Resend',
	'Vous pouvez demander un nouveau lien de vérification :':
		'You can request a new verification link:',
	'Un e-mail de vérification vous a été envoyé à {email}.':
		'A verification email has been sent to {email}.',
	'Déjà un compte ? {connexion}': 'Already have an account? {connexion}',
};
