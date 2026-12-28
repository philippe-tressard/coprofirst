/**
 * Le domaine « admin-7 » du catalogue anglais (#3301) : l’administration, suite du domaine « admin-3 » (canaux, télémétrie, maintenance). La clé est le libellé
 * français ; les termes de copropriété viennent du glossaire (`GET /glossaire`).
 * Contrôle : `npm run lint:catalogue`.
 */
export const ADMIN_7: Record<string, string> = {
	'12 derniers mois': 'last 12 months',
	'30 derniers jours': 'last 30 days',
	Aboutis: 'Completed',
	'Année (12 mois)': 'Year (12 months)',
	'Années avec activité': 'Years with activity',
	'Aucun gestionnaire du site n’est désigné (Copropriété › Fonctionnement) : le filtre « sans le gestionnaire du site » n’a donc rien à écarter.':
		'No website administrator is designated (Co-owned building › General): the “without the website administrator” filter therefore has nothing to exclude.',
	'Aucune donnée de télémétrie': 'No telemetry data',
	'Cet écran n’est pas ouvert à tous les profils (conseil syndical, administrateur, propriétaire, non-locataire) : moins de comptes le voient, il n’est pas mort pour autant.':
		"This screen is not open to every profile (co-owners' council, administrator, owner, non-tenant): fewer accounts see it, but that does not make it dead.",
	'Chaque onglet ouvert signale une même erreur une seule fois. Les comptes qui ont refusé la mesure d’audience n’envoient rien. Conservation : 30 jours.':
		'Each open tab reports the same error only once. Accounts that have declined audience measurement send nothing. Retention: 30 days.',
	'Chargement des statistiques…': 'Loading statistics…',
	Dernière: 'Latest',
	'Déposer un document': 'Upload a document',
	Envois: 'Submissions',
	Geste: 'Action',
	'Impossible d’afficher les statistiques': 'Unable to display the statistics',
	Jour: 'Day',
	'Jusqu’au {date}, les agrégats ne distinguaient pas le gestionnaire : ses vues y restent comptées.':
		'Until {date}, the aggregates did not single out the website administrator: their views remain counted there.',
	"La somme des utilisateurs par page compterait plusieurs fois la même personne. Le nombre d'utilisateurs distincts est donné par l'indicateur « Utilisateurs » en haut de cette page.":
		'Adding up the users per page would count the same person several times. The number of distinct users is given by the “Users” indicator at the top of this page.',
	'Les données apparaîtront après les premières visites.':
		'Data will appear after the first visits.',
	'Les pourcentages se rapportent aux vues des pages listées ci-dessus, pas au total du site.':
		'Percentages refer to the views of the pages listed above, not to the site total.',
	'Les vues du gestionnaire du site sont écartées des indicateurs, du graphe, de la répartition par accès, des pages, des utilisateurs, de « Qui vient » et des arrivées par notification. Les erreurs, les gestes et les durées d’affichage, sans compte, ne changent pas.':
		'The website administrator’s views are excluded from the indicators, the chart, the breakdown by access, the pages, the users, “Who comes” and arrivals by notification. Errors, actions and display times, which have no account, do not change.',
	'Les {n} écrans du site ont tous été ouverts sur la période.':
		'All {n} screens of the site were opened during the period.',
	'L’administration compte pour un seul écran : ses onglets ne se distinguent pas dans la mesure. Un écran de détail (un dossier, un sondage) n’est pas dans cette liste.':
		'Administration counts as a single screen: its tabs are not told apart in the measurement. A detail screen (a case, a poll) is not in this list.',
	'Mois (30 j)': 'Month (30 d)',
	'Mois avec activité': 'Months with activity',
	'Moy. utilisateurs / jour': 'Avg. users / day',
	'Moy. vues / an': 'Avg. views / year',
	'Moy. vues / jour': 'Avg. views / day',
	'Moy. vues / mois': 'Avg. views / month',
	'Moy. vues / utilisateur': 'Avg. views / user',
	Ouvertures: 'Opens',
	'Page et erreur': 'Page and error',
	'Pages diff.': 'Distinct pages',
	'Pages distinctes visitées': 'Distinct pages visited',
	'Pages vues': 'Page views',
	'Pages vues (12 mois)': 'Page views (12 months)',
	'Pages vues (30 j)': 'Page views (30 d)',
	'Pages vues (total)': 'Page views (total)',
	"Pages vues aujourd'hui": 'Page views today',
	'Répondre à un dossier': 'Reply to a case',
	'Sans le gestionnaire du site': 'Without the website administrator',
	"Statistiques d'utilisation : qui utilise quoi et quand.":
		'Usage statistics: who uses what, and when.',
	'Statistiques indisponibles pour le moment.': 'Statistics unavailable for now.',
	'Total (10 ans)': 'Total (10 years)',
	'Toutes les vues de la période viennent de : {canal}. L’application ne compte ses pages vues que depuis la version qui les envoie.':
		'All views in the period come from: {canal}. The app only counts its page views from the version that sends them.',
	'Un utilisateur qui passe par le site et par l’application compte dans les deux lignes : la colonne « Utilisateurs » ne s’additionne pas.':
		'A user who comes through both the site and the app counts in both rows: the “Users” column does not add up.',
	'Une ouverture est comptée quand le formulaire s’affiche, un envoi quand l’enregistrement a réussi. Rien de ce qui est saisi n’est transmis. Les comptes qui ont refusé la mesure d’audience n’envoient rien. Conservation : 30 jours.':
		'An open is counted when the form appears, a submission when saving succeeded. Nothing that is typed is sent. Accounts that have declined audience measurement send nothing. Retention: 30 days.',
	'Une personne compte une fois par jour où elle a ouvert la page, et ces jours s’additionnent : venue dix jours, elle compte pour dix.':
		'A person counts once for each day they opened the page, and those days add up: someone who came on ten days counts as ten.',
	"Utilisateurs actifs aujourd'hui": 'Active users today',
	'Utilisateurs cumulés': 'Cumulative users',
	'Utilisateurs uniques (pic)': 'Unique users (peak)',
	"Utilisation de l'application": 'Application usage',
	'Voter à un sondage': 'Vote in a poll',
	Vues: 'Views',
	'aucun formulaire ouvert': 'no form opened',
	'aucune donnée sur la période': 'no data for the period',
	'aucune vue sur la période': 'no views in the period',
	'aujourd’hui': 'today',
	"enregistrée avant l'ouverture de la session ou après son expiration. C'est ce qui explique l'écart avec le tableau « Utilisateurs les plus actifs ».":
		'recorded before the session opened or after it expired. This explains the gap with the “Most active users” table.',
	"enregistrées avant l'ouverture de la session ou après son expiration. C'est ce qui explique l'écart avec le tableau « Utilisateurs les plus actifs ».":
		'recorded before the session opened or after it expired. This explains the gap with the “Most active users” table.',
	'jour le plus actif': 'busiest day',
	utilisateurs: 'users',
	'Dont {nombre} vue non rattachée à un utilisateur':
		'Including {nombre} view not linked to a user',
	'Dont {nombre} vues non rattachées à un utilisateur':
		'Including {nombre} views not linked to a user',
	'{n} page': '{n} page',
	'{n} pages': '{n} pages',
	'{part} du canal': '{part} of the channel',
	'{quand} — {n} vues': '{quand} — {n} views',
	'{quand} — {n} vues, {u} uniques': '{quand} — {n} views, {u} unique',
	Écran: 'Screen',
	'{nombre} écran sur {total} n’a reçu aucune visite.':
		'{nombre} screen out of {total} has had no visit.',
	'{nombre} écrans sur {total} n’ont reçu aucune visite.':
		'{nombre} screens out of {total} have had no visit.',
	'⚠️ Erreurs vues par les résidents': '⚠️ Errors seen by residents',
	'✅ Gestes aboutis': '✅ Completed actions',
	'✅ aucune erreur signalée': '✅ no error reported',
	'🏅 Utilisateurs les plus actifs': '🏅 Most active users',
	'🏆 Record jour': '🏆 Day record',
	'🏆 Record mois': '🏆 Month record',
	'🏆 Top pages': '🏆 Top pages',
	'💤 Écrans non visités': '💤 Unvisited screens',
	'📊 Indicateurs et fréquentation': '📊 Indicators and traffic',
	'📱 Accès : web ou application, par appareil': '📱 Access: web or app, by device',
	'🔺 Heure de pointe': '🔺 Peak hour',
	"⬇️ Exporter au format d'import": '⬇️ Export in the import format',
	"Ce que l'application sait aujourd'hui, dans les colonnes que l'import relit.":
		'What the application knows today, in the columns the import reads back.',
	"Les badges perdus n'y sont pas : le format n'a pas de colonne pour le dire.":
		'Lost access fobs are left out: the format has no column to say so.',
	"Une télécommande n'y dit pas sa place, seulement son copropriétaire.":
		'A remote control does not state its parking space there, only its co-owner.',
	'Réponses indisponibles pour le moment.': 'Answers unavailable for now.',
	'Refusent la mesure': 'Refuse measurement',
	'Acceptent la mesure': 'Accept measurement',
	'{n} accepte': '{n} accepts',
	'{n} acceptent': '{n} accept',
	'{n} refuse': '{n} refuses',
	'{n} refusent': '{n} refuse',
	'Sans réponse : {n}': 'No answer: {n}',
	'Réponse du': 'Answered on',
};
