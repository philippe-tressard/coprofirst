/**
 * Le domaine « admin-6 » du catalogue anglais (#3301) : l’administration, suite du domaine « admin-2 » (installations, équipements, IA). La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ADMIN_6: Record<string, string> = {
	// ── L’onglet de l’assistant IA, le commun (`OngletIA`)
	'votre point d’accès Azure': 'your Azure endpoint',
	'nom de votre déploiement': 'your deployment name',
	'Les usages de l’assistant n’ont pas pu être lus': 'The assistant’s uses could not be read',
	'Configuration enregistrée': 'Configuration saved',
	'Liste indisponible': 'List unavailable',
	'Commun — le service': 'Common — the service',
	'Coupé, aucune icône ✨ n’apparaît et aucun appel n’est facturé, quel que soit l’usage. Chaque usage a en plus sa propre activation, ci-dessous.':
		'Switched off, no ✨ icon appears and no call is billed, whatever the use. Each use also has its own activation, below.',
	'Clé d’API': 'API key',
	'Elle n’est jamais renvoyée par le serveur, même à un administrateur. Une seule clé pour tous les usages.':
		'The server never sends it back, not even to an administrator. One key for all uses.',
	'Adresse du service': 'Service address',
	'adresse par défaut': 'default address',
	'Obligatoire : Azure n’a pas d’adresse publique, chaque client a la sienne.':
		'Required: Azure has no public address, each customer has their own.',
	'À renseigner seulement pour passer par un relais compatible.':
		'Only fill in to go through a compatible relay.',
	'Version d’API': 'API version',
	'La version indiquée dans votre portail Azure.': 'The version shown in your Azure portal.',
	'Délai d’attente': 'Timeout',
	'En secondes. Au-delà, on renonce et l’écran le dit':
		'In seconds. Beyond that, the request is dropped and the screen says so',
	'le champ reste saisissable à la main.': 'the field can still be filled in by hand.',
	'Par usage': 'By use',
	'son modèle': 'its model',
	'son prompt': 'its prompt',
	et: 'and',
	'ses limites d’appels': 'its call limits',
	'Lecture des usages…': 'Reading the uses…',
	'Envoyer le document du contrat au service': 'Send the contract document to the service',
	'tous les documents du contrat': 'all the contract documents',
	'l’initial, ses avenants, ses conditions générales : n’en lire qu’un rendrait les montants faux dès le premier avenant. Rien d’autre ne part : ni pièce jointe d’une affaire, ni document d’un autre contrat.':
		'the original, its amendments, its general terms: reading only one would make the amounts wrong from the first amendment. Nothing else is sent: no attachment of a case, no document of another contract.',

	// ── Un usage de l’assistant (`BlocUsageIA`, `TestUsageIA`)
	'{modele} (enregistré)': '{modele} (saved)',
	'La recherche du tarif a échoué': 'The price lookup failed',
	Désactivé: 'Disabled',
	Activation: 'Activation',
	'Activer cet usage': 'Enable this use',
	'Désactivé, cet usage ne sert nulle part': 'Disabled, this use serves nowhere',
	'ni icône ✨, ni traitement automatique': 'no ✨ icon, no automatic processing',
	'et aucun appel n’est facturé. L’activation globale, dans le bloc Commun, coupe tous les usages d’un geste.':
		'and no call is billed. The global activation, in the Common block, switches off all uses at once.',
	'Ouvert aux copropriétaires': 'Open to co-owners',
	'Décochée, seuls le conseil syndical et l’administration s’en servent. Cochée, tous les copropriétaires aussi':
		"Unticked, only the co-owners' council and the administration use it. Ticked, all co-owners too",
	'ni les locataires, ni les mandataires, ni le syndic. Les limites d’appels ci-dessous valent pour chacun. À décocher en cas d’abus : le conseil syndical garde l’accès.':
		"not tenants, letting agents or the managing agent. The call limits below apply to each of them. Untick in case of abuse: the co-owners' council keeps access.",
	Modèle: 'Model',
	'— choisir un modèle —': '— choose a model —',
	'Chercher et enregistrer le tarif de ce modèle': 'Look up and save this model’s price',
	'Lecture…': 'Reading…',
	'Voir les modèles disponibles': 'See the available models',
	'{n} modèle accessible avec cette clé, du plus récent au plus ancien.':
		'{n} model available with this key, newest first.',
	'{n} modèles accessibles avec cette clé, du plus récent au plus ancien.':
		'{n} models available with this key, newest first.',
	'Chaque usage a SON modèle : un modèle plus capable rend un texte plus fidèle, et coûte plus cher par appel.':
		'Each use has ITS OWN model: a more capable model gives a more faithful text, and costs more per call.',
	'Saisissez l’{identifiant} à la main': 'Enter the {identifiant} by hand',
	'identifiant d’API': 'API identifier',
	'pas le nom commercial.': 'not the commercial name.',
	'Enregistrez d’abord une clé dans le bloc Commun : la liste des modèles se lit avec elle.':
		'First save a key in the Common block: the list of models is read with it.',
	'L’{identifiant}, pas le nom commercial. Obligatoire : un usage sans modèle ne peut pas appeler.':
		'The {identifiant}, not the commercial name. Required: a use without a model cannot make calls.',
	'Sur Azure, indiquez le nom de votre déploiement.':
		'On Azure, enter the name of your deployment.',
	'Le bouton ci-dessus demande au fournisseur ce que votre clé peut appeler.':
		'The button above asks the provider what your key can call.',
	'Par défaut du modèle': 'Model default',
	'Effort de raisonnement': 'Reasoning effort',
	'Un modèle qui raisonne pense avant d’écrire, et ces jetons se paient comme la réponse. Faible suffit pour mettre en forme ou reformuler ; moyen ou élevé pour lire et résumer un document. Un modèle qui ne raisonne pas ignore ce réglage.':
		'A reasoning model thinks before writing, and those tokens are paid for like the answer. Low is enough to format or rephrase; medium or high to read and summarise a document. A model that does not reason ignores this setting.',
	'Longueur maximale de la réponse': 'Maximum answer length',
	coût: 'cost',
	'En jetons, et c’est un plafond de {cout} autant que de longueur : seuls les jetons réellement produits sont facturés. Un modèle récent raisonne avant d’écrire, et ce raisonnement compte dans le plafond':
		'In tokens, and it is a {cout} ceiling as much as a length one: only the tokens actually produced are billed. A recent model reasons before writing, and that reasoning counts towards the ceiling',
	'une réponse coupée vient de ce champ, pas du modèle. Valeur d’origine : {n}.':
		'a cut-off answer comes from this field, not from the model. Original value: {n}.',
	Prompt: 'Prompt',
	'Consigne donnée au modèle': 'Instruction given to the model',
	'Rétablir le prompt d’origine': 'Restore the original prompt',
	'Prompt d’origine': 'Original prompt',
	'Copie de l’origine': 'Copy of the original',
	'Prompt modifié': 'Prompt modified',
	copie: 'copy',
	'Ce texte est identique au prompt d’origine, mais il en est une {copie} : il ne suivra pas ses évolutions. « Rétablir le prompt d’origine » vide le champ, et c’est alors la version livrée par l’application qui sert':
		'This text is identical to the original prompt, but it is only a {copie} that will not follow its changes. “Restore the original prompt” empties the field, and the version shipped with the application is then used',
	'celle-là se met à jour avec elle.': 'that one is updated with it.',
	diffère: 'differs',
	'Ce texte {differe} du prompt d’origine livré par cette version de l’application. C’est normal si vous l’avez adapté ; si vous attendiez une consigne plus récente, « Rétablir le prompt d’origine » la reprend.':
		'This text {differe} from the original prompt shipped with this version of the application. That is normal if you adapted it; if you expected a more recent instruction, “Restore the original prompt” brings it back.',
	'C’est le contexte que reçoit le modèle avant le texte à traiter : le ton, les interdits, la structure attendue. Vous pouvez y ajouter des consignes ou modifier le gabarit. La matière':
		'It is the context the model receives before the text to process: the tone, what is off-limits, the expected structure. You can add instructions or change the template. The material',
	'la fiche, les documents, la description saisie':
		'the record, the documents, the description entered',
	'est ajoutée par l’application, et le {format} que l’application sait relire est imposé par elle : un prompt réécrit ne peut pas le casser.':
		'is added by the application, and the {format} that the application can read back is imposed by it: a rewritten prompt cannot break it.',
	'format de réponse': 'response format',
	'{fournisseur} · {modele} — réponse « {reponse} » en {duree} ms':
		'{fournisseur} · {modele} — answer “{reponse}” in {duree} ms',
	'Le test a échoué': 'The test failed',
	Vérification: 'Check',
	'cet usage': 'this use',
	enregistrée: 'saved',
	'Test en cours…': 'Testing…',
	'🔌 Tester la connexion': '🔌 Test the connection',

	// ── Le coût d’un usage (`CoutUsageIA`, `PRIX`)
	'Prix des jetons envoyés': 'Price of tokens sent',
	'Comme la grille de votre fournisseur.': 'As in your provider’s price list.',
	'Prix des jetons produits': 'Price of tokens produced',
	'La réponse, raisonnement compris. Sans prix, la consommation (Maintenance) s’affiche en jetons seuls.':
		'The answer, reasoning included. Without a price, usage (Maintenance) is shown in tokens only.',
	'Prix des jetons en cache': 'Price of cached tokens',
	'L’entrée déjà vue, que le fournisseur relit en cache et facture moins cher (« cached input »). Vide : elle compte au prix des jetons envoyés.':
		'Input already seen, which the provider reads back from cache and bills for less (“cached input”). Empty: it counts at the price of tokens sent.',
	'→ {n} appel ≈ {montant} par mois (estimation)': '→ {n} call ≈ {montant} per month (estimate)',
	'→ {n} appels ≈ {montant} par mois (estimation)': '→ {n} calls ≈ {montant} per month (estimate)',
	'Coût et limites': 'Cost and limits',
	'Appels maximum par mois': 'Maximum calls per month',
	'Aucune limite': 'No limit',
	'Les appels réussis, du premier au dernier jour du mois. Atteint, l’usage est refusé avant tout envoi':
		'Successful calls, from the first to the last day of the month. Once reached, the use is refused before anything is sent',
	'l’automatique s’arrête': 'automatic processing stops',
	'et le contrôle de 6 h le signale. Vide : aucune limite.':
		'and the 6 am check reports it. Empty: no limit.',
	'Appels maximum par heure et par personne': 'Maximum calls per hour and per person',
	'Sur l’heure glissante, pour qui fait le geste ; l’appel automatique n’y est pas soumis. Vide : aucune limite.':
		'Over a rolling hour, for whoever makes the request; automatic calls are not subject to it. Empty: no limit.',
	'{libelle} ($ / million)': '{libelle} ($ / million)',
	'Non renseigné': 'Not filled in',
	'1er essai': '1st trial',
	'effort {effort}, le {date} :': 'effort {effort}, on {date}:',
	'{n} jeton': '{n} token',
	'{n} jetons': '{n} tokens',
	'renseignez les prix pour en avoir le coût': 'fill in the prices to get its cost',
	'Pas encore d’essai avec ce modèle et cet effort : le premier appel réussi en donnera le coût. Le test de connexion ne compte pas.':
		'No trial yet with this model and this effort: the first successful call will give its cost. The connection test does not count.',
	'Ce mois-ci : {n} appel sur {total}.': 'This month: {n} call out of {total}.',
	'Ce mois-ci : {n} appels sur {total}.': 'This month: {n} calls out of {total}.',
	'Ce mois-ci : {n} appel.': 'This month: {n} call.',
	'Ce mois-ci : {n} appels.': 'This month: {n} calls.',
	'Tarif enregistré': 'Price saved',

	// ── La consommation de l’assistant (`ConsommationIA`)
	'Consommation de l’assistant IA': 'AI assistant usage',
	'Chaque appel au fournisseur, compté en jetons': 'Each call to the provider, counted in tokens',
	'la question envoyée et la réponse produite. Le coût est estimé au tarif saisi pour chaque usage dans {assistant}, où se règlent aussi ses {limites}, par mois et par heure : atteintes, l’appel est refusé avant tout envoi, et le contrôle de 6 h signale la limite du mois. Aucune question ni réponse n’est conservée.':
		'the question sent and the answer produced. The cost is estimated at the price entered for each use in {assistant}, where you also set its {limites}, per month and per hour: once reached, the call is refused before anything is sent, and the 6 am check reports the monthly limit. No question or answer is kept.',
	'limites d’appels': 'call limits',
	'Impossible d’afficher la consommation': 'Unable to display usage',
	'Aucun appel enregistré': 'No calls recorded',
	'Le compte commence au premier appel à l’assistant après cette mise à jour.':
		'Counting starts with the first call to the assistant after this update.',
	'Limites de {mois}': 'Limits for {mois}',
	'{n} / {limite} appels ({part})': '{n} / {limite} calls ({part})',
	'Limite du mois de {usage}': 'Monthly limit for {usage}',
	'coût non renseigné': 'cost not filled in',
	'{montant} estimés': '{montant} estimated',
	'{n} appel': '{n} call',
	'{n} appels': '{n} calls',
	'{envoyes} envoyés dont {cache} en cache, {produits} produits':
		'{envoyes} sent including {cache} cached, {produits} produced',
	'{envoyes} envoyés, {produits} produits': '{envoyes} sent, {produits} produced',
	'{n} en échec': '{n} failed',
	'{n} refusé à la limite': '{n} refused at the limit',
	'{n} refusés à la limite': '{n} refused at the limit',
	'Chaque usage règle {modele}, {prompt} et {limites}, et se teste séparément. Tout s’enregistre avec le bouton en bas de page.':
		'Each use sets {modele}, {prompt} and {limites}, and is tested separately. Everything is saved with the button at the bottom of the page.',
	'Sans lui, quatre sections de la synthèse sur sept restent vides : montants, prestations incluses et exclues ne vivent que dans le PDF. Sont transmis {documents}':
		'Without it, four of the seven sections of the summary stay empty: amounts and included and excluded services only exist in the PDF. What is sent is {documents}',
	'Ce test pose une vraie question au modèle de {usage} et attend sa réponse.':
		'This test asks a real question to the model of {usage} and waits for its answer.',
	'Il porte sur la configuration {enregistree} : cliquez d’abord sur « Enregistrer » si vous venez de modifier un champ. L’usage n’a pas besoin d’être activé.':
		'It uses the {enregistree} configuration: click “Save” first if you have just changed a field. The use does not need to be enabled.',
};
