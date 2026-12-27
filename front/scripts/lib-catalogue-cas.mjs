/**
 * **Les cas de l'autotest du catalogue** (`check-catalogue.mjs --selftest`) — chaque règle
 * de `lib-catalogue.mjs` sur son cas fautif et sur son cas zéro. Séparés des règles au
 * lot 5 (#3300) : le module passait les 500 lignes (`standards/02` §6).
 */
import {
	estFragment,
	appelsDeTraduction,
	codesDeRefusInconnus,
	estCatalogueTraduit,
	fautesDuCatalogue,
	fichiersAtteints,
	formeEmployee,
	formesRetirees,
	libellesParDefaut,
	modulesImportes,
	renduAsynchrone,
	termesEmployes,
	texteEnDur,
	toastsEnDur,
} from './lib-catalogue.mjs';
import { fautesHomonymes, pairesDeLApi } from './lib-homonymes.mjs';
import { fautesDesContextes, pluriels } from './lib-contextes.mjs';
import { contexteDe, sansContexte } from '../src/lib/i18n/contexte.ts';

/** Les cas de l'autotest ; `verifier(titre, obtenu, attendu)` porte le journal. */
export function casCatalogue(verifier) {
	const glossaire = {
		lot: { fr: 'lot', en: 'unit' },
		copropriete: { fr: 'copropriété', en: 'co-owned building' },
		reglement: { fr: 'règlement de copropriété', en: 'co-ownership rules' },
		cs: { fr: 'CS', en: "co-owners' council", retirees: ['council'] },
		coproprietaire_occupant: { fr: 'copropriétaire occupant', en: 'owner-occupier' },
		ag: { fr: 'AG', en: 'general meeting', court: 'Meeting', retirees: ['GM'] },
		mandataire: { fr: 'mandataire', en: 'letting agent' },
		mandataire_en_ag: { fr: 'mandataire', en: 'proxy holder' },
		badge: { fr: 'badge', en: 'access fob', retirees: ['fob'] },
		appel_de_fonds: { fr: 'appel de fonds', en: 'call for funds' },
	};
	const base = (sur = {}) => ({
		utilisees: [{ fichier: 'a.svelte', ligne: 1, cle: 'Mes lots' }],
		dynamiques: [],
		declarees: [],
		domaines: { habillage: { 'Mes lots': 'My units' } },
		fusion: { 'Mes lots': 'My units' },
		glossaire,
		identiques: {},
		...sur,
	});
	const n = (sur) => fautesDuCatalogue(base(sur)).length;
	verifier('le catalogue conforme passe', n(), 0);
	verifier(
		'une clé sans traduction est refusée',
		n({ utilisees: [{ fichier: 'a.svelte', ligne: 1, cle: 'Se connecter' }, ...base().utilisees] }),
		1,
	);
	verifier('une traduction que personne n’emploie est refusée', n({ utilisees: [] }), 1);
	verifier(
		'une variable perdue est refusée',
		n({
			utilisees: [{ fichier: 'a', ligne: 1, cle: 'Bonjour {prenom}' }],
			domaines: { a: { 'Bonjour {prenom}': 'Hello' } },
			fusion: { 'Bonjour {prenom}': 'Hello' },
		}),
		1,
	);
	verifier(
		'un terme du glossaire traduit autrement est refusé',
		n({ domaines: { habillage: { 'Mes lots': 'My lots' } }, fusion: { 'Mes lots': 'My lots' } }),
		1,
	);
	verifier(
		'le terme le plus long retire le plus court',
		termesEmployes('Le règlement de copropriété', glossaire).map((t) => t.code),
		['reglement'],
	);
	verifier(
		'le pluriel d’un terme composé est le même terme',
		termesEmployes('Copropriétaires occupants', glossaire).map((t) => t.code),
		['coproprietaire_occupant'],
	);
	verifier('un sigle se lit à la casse près', termesEmployes('le cs du mois', glossaire).length, 0);
	//  Une variable n'est pas un mot (#3368) : « {lot} introuvable » ne dit pas « lot ».
	verifier('une variable {…} n’est pas un terme', termesEmployes('{lot} du {lot}', glossaire), []);
	verifier(
		'… le terme hors variable se lit encore',
		termesEmployes('Le lot {lot}', glossaire).map((t) => t.code),
		['lot'],
	);
	//  Le glossaire v2 (#3344) : forme courte, homonymes, formes retirées.
	const une = (cle, en, sur = {}) =>
		n({
			utilisees: [{ fichier: 'a', ligne: 1, cle }],
			domaines: { a: { [cle]: en } },
			fusion: { [cle]: en },
			...sur,
		});
	verifier('la forme courte d’un terme est admise', une('AG', 'Meeting'), 0);
	//  Le pluriel d'un terme anglais composé porte sur chaque mot (#3376) : « calls for funds »
	//  dit « call for funds ».
	verifier(
		'le pluriel d’un terme anglais composé',
		une('Les appels de fonds', 'The calls for funds'),
		0,
	);
	verifier(
		'… mais un autre terme reste refusé',
		une('Les appels de fonds', 'The payment requests'),
		1,
	);
	verifier(
		'un terme employé se lit au pluriel de chacun de ses mots',
		['calls for funds', 'call for funds', 'callers for fun'].map((t) =>
			formeEmployee(t, 'call for funds'),
		),
		[true, true, false],
	);
	verifier('un mot français à deux notions admet chacune', une('Mandataire', 'Proxy holder'), 0);
	verifier('… et refuse le reste', une('Mandataire', 'Agent'), 1);
	verifier('une forme retirée est refusée', une('Conseil', 'Council'), 1);
	verifier('une forme retirée au pluriel est refusée', formesRetirees('Two fobs', glossaire), [
		'fob',
	]);
	verifier(
		'une forme admise qui contient la forme retirée passe',
		formesRetirees('The co-owners’ council and the access fobs', glossaire),
		[],
	);
	verifier('un sigle retiré se lit à la casse près', formesRetirees('the gm of', glossaire), []);
	verifier('un sigle retiré est refusé', formesRetirees('Next GM', glossaire), ['GM']);
	verifier(
		'une exception au glossaire fait taire le terme',
		une('sans pouvoir AG', 'without being able', {
			horsNotion: { 'sans pouvoir AG': 'le verbe' },
		}),
		0,
	);
	verifier(
		'une exception qui ne sert plus est refusée',
		n({ horsNotion: { 'Clé disparue': 'r' }, retireesHorsNotion: { 'Autre clé': 'r' } }),
		2,
	);
	verifier(
		'une clé traduite dans deux domaines est refusée',
		n({ domaines: { a: { 'Mes lots': 'My units' }, b: { 'Mes lots': 'My units' } } }),
		1,
	);
	verifier('un domaine absent du catalogue publié est refusé', n({ fusion: {} }), 1);
	verifier(
		'un appel à clé non littérale est refusé',
		n({ dynamiques: [{ fichier: 'b.svelte', ligne: 3, extrait: 't(x)' }] }),
		1,
	);
	verifier(
		'un appel dynamique déclaré exige la traduction de ses clés',
		n({
			dynamiques: [{ fichier: 'b.svelte', ligne: 3, extrait: 't(x)' }],
			declarees: [{ fichier: 'b.svelte', cles: ['Accueil'], raison: 'test' }],
		}),
		1,
	);
	verifier(
		'une déclaration dynamique morte est refusée',
		n({ declarees: [{ fichier: 'b.svelte', cles: [], raison: 'test' }] }),
		1,
	);
	verifier(
		'une traduction qui recopie sa clé est refusée',
		n({
			utilisees: [{ fichier: 'a', ligne: 1, cle: 'FAQ' }],
			domaines: { a: { FAQ: 'FAQ' } },
			fusion: { FAQ: 'FAQ' },
		}),
		1,
	);
	verifier(
		'… sauf déclarée',
		n({
			utilisees: [{ fichier: 'a', ligne: 1, cle: 'FAQ' }],
			domaines: { a: { FAQ: 'FAQ' } },
			fusion: { FAQ: 'FAQ' },
			identiques: { FAQ: 'sigle commun' },
		}),
		0,
	);
	verifier('une déclaration IDENTIQUES morte est refusée', n({ identiques: { FAQ: 'x' } }), 1);
	verifier(
		'les clés d’un fichier, aux deux guillemets, et la clé dynamique',
		appelsDeTraduction(`{$t('Se connecter')}\n{$t("L'adresse")}\n{$t(item.label)}`),
		{
			cles: [
				{ cle: 'Se connecter', ligne: 1 },
				{ cle: "L'adresse", ligne: 2 },
			],
			dynamiques: [{ ligne: 3, extrait: '$t(item.label' }],
		},
	);
	verifier('un commentaire ne compte pas', appelsDeTraduction("// t('Vieux')").cles, []);
	verifier(
		'texte en dur d’une zone traduite',
		texteEnDur("<p>Connexion</p>\n<p>{$t('Connexion')}</p>\n<span>·</span>").map((f) => f.ligne),
		[1],
	);
	verifier(
		'attribut lu en dur',
		texteEnDur('<a aria-label="Fermer" title={$t(\'Ouvrir\')}>{nom}</a>').length,
		1,
	);
	verifier(
		'l’entrée « Tous » d’une rangée de pastilles écrite en dur',
		texteEnDur('<ChoixPastilles options={o} tous="Toutes" />').length,
		1,
	);
	verifier(
		'une expression sur plusieurs lignes n’est pas du texte',
		texteEnDur('<p>\n{mention(\n\ta,\n\tb,\n)}\n</p>').length,
		0,
	);
	verifier(
		'un texte déclaré français (`lang="fr"`) n’est pas relevé, et lui seul',
		texteEnDur(
			'<div lang="fr">\n<p>Finalité <a href="/x">politique</a></p>\n</div>\n<p>Autre</p>',
		).map((f) => f.ligne),
		[4],
	);
	verifier(
		'une entité n’est pas du texte',
		texteEnDur('<p>{a}&nbsp;&#x1F4CB;&amp;</p>\n<p>Mot&nbsp;</p>').map((f) => f.ligne),
		[2],
	);
	verifier('un attribut traduit passe', texteEnDur("<a title={$t('Ouvrir')}>{nom}</a>").length, 0);
	verifier(
		'un code de refus que l’API ne sert pas est refusé, et lui seul',
		codesDeRefusInconnus({ a: 'connu', b: 'renomme' }, { connu: {} }).length,
		1,
	);
	verifier(
		'la seconde clé d’un accord en nombre est lue',
		appelsDeTraduction("{$tn('{n} dossier', '{n} dossiers', n)}").cles.map((c) => c.cle),
		['{n} dossier', '{n} dossiers'],
	);
	verifier(
		'… et un accord à clé non littérale est refusé',
		appelsDeTraduction('{$tn(sing, plur, n)}').dynamiques.length,
		1,
	);
	verifier(
		'les modules importés, statiques et différés',
		modulesImportes(
			"import A from '#lib/components/A.svelte';\n// import X from 'x';\nconst B = () => import('./B.svelte');",
		),
		['#lib/components/A.svelte', './B.svelte'],
	);
	verifier(
		'les fichiers atteints de proche en proche, sans boucler',
		[...fichiersAtteints(['p'], (f) => ({ p: ['a'], a: ['b', 'p'], b: [] })[f] ?? [])].sort(),
		['a', 'b', 'p'],
	);
	verifier(
		'un toast écrit en dur est relevé, gabarit compris',
		toastsEnDur(
			"toast('error', 'Échec');\ntoast('success', `${n} envoyés`);\ntoast('error', messageErreur(e));\ntoast('success', $t('Envoyé'));\ntoast('info', `${nom}`);",
		).map((f) => f.ligne),
		[1, 2],
	);

	verifier(
		'un script fermé par `</script >` est masqué en entier',
		texteEnDur('<script>\nconst gabarit = \'<a title="Fermer">\';\n</script >\n<p>{x}</p>').length,
		0,
	);
	verifier('un catalogue traduit se reconnaît', estCatalogueTraduit('lib/i18n/en/auth.ts'), true);
	verifier('le module de langue n’en est pas un', estCatalogueTraduit('lib/i18n/index.ts'), false);
	verifier(
		'le rendu asynchrone est refusé',
		renduAsynchrone('experimental: { async: true }'),
		true,
	);
	verifier('… et son absence passe', renduAsynchrone('compilerOptions: {}'), false);

	//  Les homonymes (#3358) : « Site manager » disait deux personnes.
	const avant = [
		['Gestionnaire du Site', 'Site manager'],
		['Chef de chantier', 'Site manager'],
	];
	verifier('une traduction pour deux notions est refusée', fautesHomonymes(avant, {}).length, 1);
	verifier('… sauf déclarée', fautesHomonymes(avant, { 'Site manager': 'x' }).length, 0);
	verifier(
		'un accord de genre ou de nombre n’est pas un homonyme',
		fautesHomonymes(
			[
				['Annulé', 'Cancelled'],
				['Annulée', 'Cancelled'],
				['Annulés', 'Cancelled'],
			],
			{},
		).length,
		0,
	);
	verifier(
		'… ni celui d’un article (« ne le lit », « ne la lit »)',
		fautesHomonymes(
			[
				['Personne ne le lit.', 'Nobody reads it.'],
				['Personne ne la lit.', 'Nobody reads it.'],
			],
			{},
		).length,
		0,
	);
	verifier(
		'une source restée identique ne compte pas',
		fautesHomonymes(
			[
				['Contact', 'Contact'],
				['Interlocuteur', 'Contact'],
			],
			{},
		).length,
		0,
	);
	verifier(
		'une déclaration qui ne sert plus est refusée',
		fautesHomonymes([['Chef de chantier', 'Site manager']], { 'Site manager': 'x' }).length,
		1,
	);
	verifier(
		'le catalogue de l’API se lit dans ses deux formes',
		pairesDeLApi({ textes: { Mme: 'Ms' }, documents: { a: { fr: 'Bâtiment', en: 'Block' } } }),
		[
			['Mme', 'Ms'],
			['Bâtiment', 'Block'],
		],
	);

	//  Les clés à contexte (#3382).
	verifier(
		'le contexte d’une clé : un mot collé à la barre, rien d’autre',
		[
			'Titre|rubrique',
			'Titre',
			'A | B',
			'Copropriétaire | Locataire',
			'X|Rubrique',
			'A |b',
			'|b',
		].map(contexteDe),
		['rubrique', null, null, null, null, null, null],
	);
	verifier(
		'le français perd le contexte, et seulement lui',
		['Titre|rubrique', 'A | B', 'A |b', '|b'].map(sansContexte),
		['Titre', 'A | B', 'A |b', '|b'],
	);
	const declarees = {
		'Titre|rubrique': { raison: 'r', fichiers: ['affiche.svelte'] },
	};
	const reunion = { Titre: 'Title', 'Titre|rubrique': 'Heading' };
	const emploi = (fichier, cle) => ({ fichier, cle, ou: `${fichier}:1` });
	verifier(
		'contexte déclaré, employé où il l’est : aucune faute',
		fautesDesContextes({
			emplois: [emploi('affiche.svelte', 'Titre|rubrique'), emploi('types.ts', 'Titre')],
			declarees,
			reunion,
		}),
		[],
	);
	verifier(
		'une entité qui prend la clé de la rubrique est refusée',
		fautesDesContextes({
			emplois: [emploi('affiche.svelte', 'Titre|rubrique'), emploi('types.ts', 'Titre|rubrique')],
			declarees,
			reunion,
		}).length,
		1,
	);
	verifier(
		'la rubrique qui reprend la clé nue est refusée, et sa clé perdue aussi',
		fautesDesContextes({ emplois: [emploi('affiche.svelte', 'Titre')], declarees, reunion }).length,
		2,
	);
	verifier(
		'un nom invariable traduit « (s) », ou au pluriel sans |singulier, est refusé (#3333)',
		pluriels({
			'({n} avis)': '({n} reviews)',
			'{n} avis retenus': '{n} pieces of feedback selected',
			'en {n} mois': 'in {n} months',
			'en {n} mois|singulier': 'in {n} month',
			'{n} mois': '{n} month(s)',
			'{n} fichier(s)': '{n} file(s)',
			'{n} lieu(x)': '{n} place(s)',
			'{libelle} accès, retrait.': '{libelle} access, withdrawals.',
			'{n} mois|singulier': '{n} month',
		}).length,
		2,
	);
	verifier(
		'|singulier sert avec sa clé nue (le pluriel) dans le même fichier',
		fautesDesContextes({
			emplois: [emploi('a.ts', '{n} mois|singulier'), emploi('a.ts', '{n} mois')],
			declarees: { '{n} mois|singulier': { raison: 'r', fichiers: ['a.ts'] } },
			reunion: { '{n} mois|singulier': '{n} month', '{n} mois': '{n} months' },
		}).length,
		0,
	);
	verifier(
		'|singulier sans son pluriel est refusé',
		fautesDesContextes({
			emplois: [emploi('a.ts', '{n} mois|singulier')],
			declarees: { '{n} mois|singulier': { raison: 'r', fichiers: ['a.ts'] } },
			reunion: { '{n} mois|singulier': '{n} month', '{n} mois': '{n} months' },
		}).length,
		1,
	);
	verifier(
		'un fragment de phrase est reconnu, une phrase entière non (#3333)',
		['Saisissez l’', "et l'", ' : il faut recevoir les deux messages.', ' :', 'à la main '].filter(
			estFragment,
		).length +
			['Saisissez l’{mot} à la main', '{titre} :', 'Titre|rubrique'].filter(estFragment).length,
		5,
	);
	verifier(
		'un libellé par défaut français d’une prop est refusé (#3415)',
		libellesParDefaut("<script>\n\texport let libelleAnnuler = 'Annuler';\n</script>").map(
			(f) => f.ligne,
		),
		[2],
	);
	verifier(
		'un défaut entre guillemets doubles est refusé aussi',
		libellesParDefaut('export let libelle = "Aujourd\'hui";').length,
		1,
	);
	verifier(
		'cas zéro : un code, un défaut absent, un nom de section admis passent',
		libellesParDefaut(
			"export let variante = 'info';\nexport let libelle: string | undefined = undefined;\n" +
				"export let titre = 'Description';",
			new Set(['Description']),
		).length,
		0,
	);
	verifier(
		'une clé à contexte non déclarée est refusée',
		fautesDesContextes({
			emplois: [emploi('affiche.svelte', 'Titre|rubrique'), emploi('b.svelte', 'Valider|compte')],
			declarees,
			reunion,
		}).length,
		1,
	);
	verifier(
		'un contexte traduit comme la clé nue est refusé (une seule clé suffirait)',
		fautesDesContextes({
			emplois: [emploi('affiche.svelte', 'Titre|rubrique')],
			declarees,
			reunion: { Titre: 'Heading', 'Titre|rubrique': 'Heading' },
		}).length,
		1,
	);
}
