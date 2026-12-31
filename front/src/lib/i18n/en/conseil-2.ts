/**
 * Le domaine « conseil-2 » du catalogue anglais (#3301) : l’Espace CS, suite du domaine « conseil ». La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const CONSEIL_2: Record<string, string> = {
	"Pré-remplir depuis le fil d'actualité": 'Pre-fill from the news feed',
	"Reprend le titre, le contenu et le périmètre de l'élément":
		'Takes the title, content and scope of the item',
	"et ses images s'il s'agit d'une actualité. Tout reste modifiable ci-dessous : l'affiche est indépendante de son origine. Toutes les {sources} encore au fil sont proposées, les {epingles} (📌) en tête ; les archivés et les contenus confidentiels ne le sont pas.":
		'and its images if it is a news item. Everything remains editable below: the notice is independent of its origin. All {sources} still in the feed are offered, with the {epingles} (📌) first; archived items and confidential content are not.',
	'actualités, dossiers et événements': 'news items, cases and events',
	épinglés: 'pinned ones',
	"Ex : Coupure d'eau — mardi 4 août": 'E.g. Water cut — Tuesday 4 August',
	Format: 'Size',
	"Le plus petit format qui accueille le texte et les photos est retenu, pour occuper le moins de place possible dans l'afficheur du hall. Sous l'A4, des pointillés de découpe sont tracés sur l'affiche.":
		'The smallest size that fits the text and photos is chosen, to take up as little room as possible in the hall display case. Below A4, cutting lines are drawn on the notice.',
	'Format imposé': 'Fixed size',
	'le message sera mis en page en {format}.': 'the message will be laid out in {format}.',
	'Prévu : {format}': 'Planned: {format}',
	'photo seule, ajustée à la zone sous le titre.':
		'photo only, fitted to the area below the heading.',
	'{n} caractère': '{n} character',
	'{n} caractères': '{n} characters',
	'titre et message': 'heading and message',
	"Imprimé sur l'affiche : il dit où elle doit être posée.":
		'Printed on the notice: it says where it must be put up.',
	"Rédigez l'annonce telle qu'elle sera affichée…": 'Write the notice as it will be displayed…',
	"Des photos, {max} au maximum, entières (jamais rognées). Avec une description, elles se placent en pied d'affiche et le texte reste l'élément central ; sans description, elles occupent toute la zone sous le titre. Une affiche avec photo ne descend jamais sous l'{format}.":
		'Photos, {max} at most, shown whole (never cropped). With a description, they sit at the foot of the notice and the text remains the central element; without a description, they fill the whole area below the heading. A notice with a photo never goes below {format}.',
	"Le groupe reçoit le titre, le message et un lien vers l'actualité d'origine — jamais le PDF.":
		'The group receives the heading, the message and a link to the original news item — never the PDF.',
	"L'affiche est générée dans tous les cas et reste téléchargeable depuis l'historique. Le conseil syndical reçoit le PDF en pièce jointe, pour impression":
		"The notice is generated in all cases and remains downloadable from the history. The co-owners' council receives the PDF as an attachment, for printing",
	'et seuls les conseillers du périmètre visé sont prévenus.':
		"and only the co-owners' council members of the targeted scope are notified.",
	'Génération…': 'Generating…',
	'Générer une affiche': 'Generate a notice',
	'Erreur de chargement des annonces': 'Error loading the notices',
	'Annonce restaurée': 'Notice restored',
	//  Les clés de la petite annonce disaient « Ad » pour une affiche de hall (#3375).
	'Annonce de hall supprimée': 'Notice deleted',
	'Aucune annonce de hall': 'No notices',
	'Annonce archivée': 'Notice archived',
	"Erreur lors de l'archivage": 'Error while archiving',
	'Annonce renvoyée au CS du périmètre': "Notice resent to the co-owners' council of the scope",
	'Erreur lors du renvoi': 'Error while resending',
	"Son PDF sera effacé ; les photos qu'elle reprend restent.":
		'Its PDF will be erased; the photos it uses remain.',
	'Elle a déjà été envoyée par courriel : les destinataires la gardent.':
		'It has already been sent by email: recipients keep it.',
	'Supprimer « {titre} » ?': 'Delete “{titre}”?',
	'Format {format}': 'Size {format}',
	'Impossible d’afficher les annonces de hall': 'Unable to display the hall notices',
	"Créez la première annonce depuis l'onglet « Nouvelle annonce ».":
		'Create the first notice from the “New notice” tab.',
	PDF: 'PDF',
	'Renvoyer au CS du périmètre': "Resend to the co-owners' council of the scope",
	'Renvoyer cette annonce au CS': "Resend this notice to the co-owners' council",
	'Restaurer cette annonce': 'Restore this notice',
	'Archiver cette annonce': 'Archive this notice',
	'Supprimer définitivement cette annonce': 'Permanently delete this notice',
	'Générée depuis une actualité': 'Generated from a news item',
	'{n} destinataire': '{n} recipient',
	'{n} destinataires': '{n} recipients',
	'Non envoyée': 'Not sent',
	'Envoyée le {date} à {destinataires}': 'Sent on {date} to {destinataires}',
	'Annonce pré-remplie ({n} image) — ajustez avant de valider':
		'Notice pre-filled ({n} image) — adjust before confirming',
	'Annonce pré-remplie ({n} images) — ajustez avant de valider':
		'Notice pre-filled ({n} images) — adjust before confirming',
	'Annonce pré-remplie — ajustez le texte avant de valider':
		'Notice pre-filled — adjust the text before confirming',
	"Erreur lors de la génération de l'aperçu": 'Error while generating the preview',
	'Annonce {format} créée et envoyée à {n} membre du CS':
		"{format} notice created and sent to {n} co-owners' council member",
	'Annonce {format} créée et envoyée à {n} membres du CS':
		"{format} notice created and sent to {n} co-owners' council members",
	'Annonce {format} créée — aucun membre du CS à notifier sur ce périmètre':
		"{format} notice created — no co-owners' council member to notify for this scope",
	"Erreur lors de la création de l'annonce": 'Error while creating the notice',
	'Nouvelle annonce': 'New notice',
	Archives: 'Archive',
	"Aperçu de l'annonce": 'Notice preview',
	"Renseignez le titre et le message, puis cliquez sur {apercu} pour voir l'affiche telle qu'elle sortira de l'imprimante.":
		'Fill in the heading and message, then click {apercu} to see the notice as it will come out of the printer.',
	'(sans objet)': '(no subject)',
	'{expediteur} · envoyé le {date}': '{expediteur} · sent on {date}',
	'Dossier #{numero}': 'Case #{numero}',
	'objet, expéditeur, n° de dossier et motif, sur 90 jours':
		'subject, sender, case no. and reason, over 90 days',
	'Seuls les {limite} plus récents s’affichent : précisez la recherche.':
		'Only the {limite} most recent are shown: refine your search.',
	'Aucun message ne correspond.': 'No messages match.',
	"Les derniers messages reçus à l'adresse des dossiers, du plus récent au plus ancien, et tous ceux qui restent à classer. Un message refusé n'est pas perdu : corrigez ce que le motif indique (le plus souvent le numéro de dossier dans l'objet), puis transférez-le de nouveau. Un message {aClasser} vient d'un correspondant connu sans désigner de dossier : ouvrez-le pour le rattacher à un dossier, en créer un ou l'écarter.":
		'The latest messages received at the cases address, newest first, and all those still to sort. A rejected message is not lost: correct what the reason indicates (most often the case number in the subject), then forward it again. A message {aClasser} comes from a known correspondent without naming a case: open it to link it to a case, create one or set it aside.',
	'à classer': 'to sort',
	'Aucun message relevé pour l’instant.': 'No message collected yet.',
	'Rafraîchir la liste des courriels': 'Refresh the email list',
	'Ajouté au fil': 'Added to the thread',
	'Transmis au conseil': "Forwarded to the co-owners' council",
	Refusé: 'Rejected',
	Ignoré: 'Ignored',
	'À classer': 'To sort',
	Rattaché: 'Linked',
	'Dossier créé': 'Case created',
	Écarté: 'Set aside',
	'Créer un dossier': 'Create a case',
	'Le courriel deviendra un dossier à part, décrit par son message. S’il concerne un dossier existant, rattachez-le plutôt.':
		'The email will become a separate case, described by its message. If it concerns an existing case, link it instead.',
	'Écarter le courriel': 'Set the email aside',
	'Rien ne sera ajouté au site, et le message gardé sera effacé. Il reste dans la boîte de réception.':
		'Nothing will be added to the site, and the stored message will be erased. It remains in the inbox.',
	Écarter: 'Set aside',
	'Rattacher à un dossier': 'Link to a case',
	'Autre dossier': 'Other case',
	'Numéro du dossier': 'Case number',
	'TK-123456': 'TK-123456',
	'Rattacher à': 'Link to',
	'Rattacher au dossier choisi': 'Link to the chosen case',
};
