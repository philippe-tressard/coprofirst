/**
 * Le domaine « admin-5 » du catalogue anglais (#3301) : l’administration, suite du domaine « admin » (imports, lots, périmètres). La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ADMIN_5: Record<string, string> = {
	'posé à la main': 'set by hand',
	Pourquoi: 'Why',
	'Produite le': 'Produced on',
	'{nombre} proposition à confiance haute.': '{nombre} proposal with high confidence.',
	'{nombre} propositions à confiance haute.': '{nombre} proposals with high confidence.',
	Proposé: 'Suggested',
	'Proposé à la saisie': 'Offered when entering',
	'Préciser la ligne': 'Specify the row',
	'Périmètre créé': 'Scope created',
	'Périmètre dupliqué': 'Scope duplicated',
	'Périmètre enregistré': 'Scope saved',
	'Périmètre supprimé': 'Scope deleted',
	'Périmètre à poser': 'Scope to set',
	'Périmètres du lot': 'Scopes of the unit',
	'Périmètres du lot {numero}': 'Scopes of unit {numero}',
	'Porte ou place du lot {numero} enregistrée': 'Door or space of unit {numero} saved',
	'Étage du lot {numero} enregistré': 'Floor of unit {numero} saved',
	'Étage attendu : un nombre entier, de {min} à {max}.':
		'Floor must be a whole number from {min} to {max}.',
	'0 = rez-de-chaussée, -1 = premier sous-sol ; vide, l’étage n’est pas connu. Enregistré en quittant le champ. Un prochain import de l’état descriptif le réécrit si son fichier donne un niveau.':
		'0 = ground floor, -1 = first basement level; left blank, the floor is not known. Saved when you leave the field. A later import of the schedule of units rewrites it if its file gives a level.',
	'Nom courant du lot {numero} enregistré': 'Everyday name of unit {numero} saved',
	'Le nom que les résidents emploient, affiché avec le numéro du lot. Enregistré en quittant le champ ; un import de l’état descriptif le garde.':
		'The name residents use, shown with the unit number. Saved when you leave the field; an import of the schedule of units keeps it.',
	'Désignation du règlement : {designation}': 'Wording in the co-ownership rules: {designation}',
	'Enregistrée en quittant le champ. Un prochain import de l’état descriptif la réécrit depuis son fichier : corrigez-le aussi.':
		'Saved when you leave the field. A later import of the schedule of units rewrites it from its file: correct the file too.',
	"Quelques minutes : l'écran se met à jour seul, et vous pouvez le quitter. Le tableau arrivera ici, avec ses contrôles":
		'A few minutes: the screen updates on its own, and you can leave it. The table will arrive here, with its checks',
	Rattacher: 'Link',
	'Rattacher les {n} lignes reconnues': 'Link the {n} recognised rows',
	'Rattacher {n} ligne(s) à leur lot ? Les copropriétaires de chaque lot en deviendront porteurs.':
		'Link {n} row(s) to their unit? The co-owners of each unit will become holders.',
	'Rattaché : {objet} est sur son lot': 'Linked: {objet} is on its unit',
	Rattachés: 'Linked',
	'Recalculer les périmètres': 'Recalculate the scopes',
	'Recalcul…': 'Recalculating…',
	'Rechercher les lots': 'Find the units',
	'reconduit tacitement': 'renewed tacitly',
	regroupement: 'grouping',
	Relation: 'Relation',
	'Remettre en attente': 'Put back to pending',
	'Remis au locataire': 'Given to the tenant',
	'Remonter d’un niveau, hors de son parent': 'Move up a level, out of its parent',
	'Remplacer les imports en attente existants': 'Replace existing pending imports',
	'Remplacer les imports non résolus — les lignes écartées sont conservées':
		'Replace unresolved imports — set-aside rows are kept',
	'Remplir depuis le règlement': 'Fill in from the co-ownership rules',
	'Retirer cet occupant': 'Remove this occupant',
	'Retirer {libelle}': 'Remove {libelle}',
	'retirée du serveur': 'removed from the server',
	'rien ne sera appliqué sans vous.': 'nothing will be applied without you.',
	'Rien à signaler.': 'Nothing to report.',
	'Réessayez, ou importez un fichier.': 'Try again, or import a file.',
	'Référence syndic de la copropriété': "Managing agent's reference for the co-owned building",
	'Réglé par l’exploitant du serveur, dans sa configuration.':
		'Set by the server operator, in its configuration.',
	Résolus: 'Resolved',
	'Résolution…': 'Resolution in progress…',
	'sans compte': 'no account',
	'Sans correspondance : {lettres}.': 'No mapping: {lettres}.',
	'Se restaure à l’identique': 'Restores identically',
	'Sinon, il est chez les copropriétaires du lot.': 'Otherwise, the co-owners of the unit hold it.',
	Somme: 'Total',
	Source: 'Source',
	'Sous les périmètres': 'Under the scopes',
	'Sous-périmètre de {libelle}': 'Sub-scope of {libelle}',
	'Suppression…': 'Deleting…',
	'Supprimer cette association': 'Delete this association',
	'Supprimer cette ligne': 'Delete this row',
	'Supprimer cette ligne du fichier ? Le badge qu’elle aurait créé reste au parc.':
		'Delete this row from the file? The access fob it would have created stays in the inventory.',
	'Supprimer la ligne': 'Delete the row',
	'Supprimer les {n} associations': 'Delete the {n} associations',
	'Sur le PC': 'On the PC',
	'Tantièmes :': 'Co-ownership shares:',
	'TC chez le locataire': 'Remote held by the tenant',
	tous: 'everyone',
	'tous (hérité)': 'everyone (inherited)',
	'Tous les baux de la résidence, actifs et terminés, se lisent dans {baux}.':
		'All the leases of the residence, current and ended, can be read in {baux}.',
	'Espace CS › Baux': "Co-owners' council area › Leases",
	'Tous les baux en cours ont leur locataire rattaché':
		'All current leases have their tenant linked',
	'Tous les contrôles sont passés.': 'All checks have passed.',
	'Toute la base dans un format qui ne doit rien au moteur, avec le nombre de lignes et une empreinte par table. La vérification la réimporte dans une base jetable et compare : rien n’est envoyé, rien n’est modifié.':
		'The whole database in an engine-independent format, with the number of rows and a fingerprint per table. Verification re-imports it into a throwaway database and compares: nothing is sent, nothing is changed.',
	'toutes les colonnes du tableau, propriétaire, locataire, lot et statut':
		'all the table columns, owner, tenant, unit and status',
	'Télécharger le gabarit vide': 'Download the empty template',
	"Téléchargez le gabarit, recopiez-y l'état descriptif du règlement, puis importez-le : rien ne touche au patrimoine avant le geste « Appliquer ».":
		'Download the template, copy the schedule of units from the co-ownership rules into it, then import it: nothing touches the property records before the “Apply” action.',
	Télécommandes: 'Remote controls',
	'un compte existe à ce nom, mais il n’est pas lié au bail.':
		'an account exists under this name, but it is not linked to the lease.',
	'Un contenu ciblé sur ce périmètre': 'Content targeted at this scope',
	'Un contrôle bloque : corrigez le fichier ou la correspondance, puis réimportez.':
		'A check is blocking: correct the file or the mapping, then re-import.',
	'Un espace géré par un tiers': 'A space managed by a third party',
	"Un logement, une cave, une place attribuée. La pastille s'en distingue à la saisie.":
		'A home, a cellar, an allocated space. Its chip stands out when entering.',
	'Un nom, un lot, un code…': 'A name, a unit, a code…',
	'un portillon, un portail. Il est alors proposé, et accepté, pour chacun.':
		'a side gate, a gate. It is then offered, and accepted, for everyone.',
	'Un dossier clos est gardé un nombre d’exercices complets selon sa catégorie. À l’échéance, il perdra ses pièces jointes, archivées sur le PC, et ses auteurs ; son texte restera, et le carnet d’entretien avec lui.':
		'A closed case is kept for a number of full financial years depending on its category. When that period ends, it will lose its attachments, archived on the PC, and its authors; its text will remain, and the maintenance log with it.',
	'un dossier, une actualité, un événement. Elle est propre à cette copropriété : renommez, réorganisez, ajoutez ou retirez ce qui n’existe pas ici.':
		'a case, a news item, an event. It belongs to this co-owned building: rename, reorganise, add or remove what does not exist here.',
	'URL publique': 'Public URL',
	utilisé: 'in use',
	Vigik: 'Vigik',
	'Visible de tous': 'Visible to everyone',
	'Vous agissez comme administrateur de la copropriété « {nom} » : ce que vous réglez ici ne vaut que pour elle.':
		'You are acting as administrator of the co-owned building “{nom}”: what you set here applies to it alone.',
	'Vous agissez comme opérateur de l’instance : ce que vous réglez ici vaut pour toute l’installation, pas seulement pour la copropriété « {nom} ».':
		'You are acting as operator of the instance: what you set here applies to the whole installation, not only to the co-owned building “{nom}”.',
	'Vérification…': 'Checking…',
	'Vérifier la restauration': 'Check the restore',
	'{cle}, nom, lot…': '{cle}, name, unit…',
	'{ecart} de trop sur {denominateur}': '{ecart} too many out of {denominateur}',
	'{ko} suppression(s) en échec ({ok} réussie(s))': '{ko} deletion(s) failed ({ok} succeeded)',
	'{libelle} — sur {denominateur}': '{libelle} — out of {denominateur}',
	'{lots} lot(s) désigné(s), {quotes} tantième(s) posé(s) ou modifié(s), {perimetres} périmètre(s) recalculé(s)':
		'{lots} unit(s) described, {quotes} co-ownership share(s) set or changed, {perimetres} scope(s) recalculated',
	'{n} absente du disque': '{n} missing from disk',
	'{n} absentes du disque': '{n} missing from disk',
	'{n} association': '{n} association',
	'{n} association(s) de « {nom} » à ses lots.': '{n} association(s) of “{nom}” with their units.',
	'{n} association(s) supprimée(s)': '{n} association(s) deleted',
	'{n} associations': '{n} associations',
	'{n} copies posées': '{n} copies created',
	'{n} copropriétaire(s) résolu(s) automatiquement': '{n} co-owner(s) resolved automatically',
	'{n} exercices après la clôture': '{n} financial years after closing',
	'{n} import(s) sans occupant — à compléter via ✏️':
		'{n} import(s) without an occupant — to complete via ✏️',
	'{n} liaison(s) automatique(s) trouvée(s)': '{n} automatic link(s) found',
	'{n} ligne(s) à confirmer : vérifiez l’occupant, puis « Valider »':
		'{n} row(s) to confirm: check the occupant, then “Confirm”',
	'{n} ligne': '{n} row',
	'{n} ligne(s) complétée(s)': '{n} row(s) completed',
	'{n} ligne(s) rattachée(s)': '{n} row(s) linked',
	'{n} lignes': '{n} rows',
	'{n} locataire sans compte': '{n} tenant without an account',
	'{n} locataires sans compte': '{n} tenants without an account',
	'{n} lot': '{n} unit',
	"{n} lot(s) lu(s) dans le règlement — relisez les contrôles, rien n'est encore appliqué":
		'{n} unit(s) read in the co-ownership rules — review the checks, nothing has been applied yet',
	"{n} lot(s) lu(s) — rien n'est encore appliqué":
		'{n} unit(s) read — nothing has been applied yet',
	'{n} lot(s) recevront leur nature, leur circulation et leurs tantièmes ; les caves et les places seront situées dans le bâtiment que dit le règlement. Rejouer le même fichier ensuite ne change rien.':
		'{n} unit(s) will receive their type, their access route and their co-ownership shares; cellars and spaces will be placed in the block stated by the co-ownership rules. Replaying the same file afterwards changes nothing.',
	'{n} lots': '{n} units',
	'{n} point(s) à savoir ne bloquent pas : ils restent à compléter.':
		'{n} point(s) to note do not block: they remain to be completed.',
	'{n} porteur': '{n} holder',
	'{n} porteurs': '{n} holders',
	'{n} périmètre(s) recalculé(s) — les périmètres posés à la main restent':
		'{n} scope(s) recalculated — scopes set by hand remain',
	'{n} rattachement manquant': '{n} missing link',
	'{n} rattachements manquants': '{n} missing links',
	'{n} utilisateur': '{n} user',
	'{n} utilisateurs': '{n} users',
	'{tables} tables, {lignes} lignes, en {duree} s.':
		'{tables} tables, {lignes} rows, in {duree} s.',
	'{taille}, {lignes} lignes, {fichiers} fichiers': '{taille}, {lignes} rows, {fichiers} files',
	'à préciser': 'to specify',
	'À vérifier': 'To check',
	'ÉCHU, à renouveler en AG': 'EXPIRED, to be renewed at the general meeting',
	Échéance: 'Deadline',
	'État descriptif': 'Schedule of units',
	'— Aucun lot (délier) —': '— No unit (unlink) —',
	'— Non lié —': '— Not linked —',
	'— sans compte —': '— no account —',
	'ℹ️ Ce périmètre est {deja} visible de tous, par héritage de son parent':
		'ℹ️ This scope is {deja} visible to everyone, inherited from its parent',
	'sera visible de {tous} et notifiera {conseil}, quel que soit leur bâtiment.':
		'will be visible to {tous} and will notify {conseil}, whatever their block.',
};
