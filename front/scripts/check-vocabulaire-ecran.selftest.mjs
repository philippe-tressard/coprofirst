// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-vocabulaire-ecran.mjs` : le vocabulaire se LIT dans la
 * déclaration de l'entité, le mot de code et le mot d'écran abandonné (« affaire »,
 * #3643) sont refusés dans un libellé lu, et ce qui n'en est pas un (code, variable,
 * exception déclarée) reste permis. Sorti du contrôle pour le garder sous 500 lignes.
 */
import {
	incoherencesDeclaration,
	libellesFautifs,
	texteVisibleFautif,
	vocabulaireDeclare,
} from './lib-vocabulaire.mjs';
import { casAnglais } from './lib-mots-anglais.mjs';

/** `exceptions` : celles du contrôle, que l'autotest éprouve telles quelles. */
export function selftestVocabulaire(EXCEPTIONS) {
	const cas = [];
	const verifier = (titre, obtenu, attendu) => {
		const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
		cas.push({ titre, ok, obtenu, attendu });
		console.log(`${ok ? '  ✓' : '  ✗'} ${titre}`);
	};

	//  Le vocabulaire se LIT, et le mot de code est facultatif.
	verifier(
		'le vocabulaire se lit dans la déclaration',
		vocabulaireDeclare([
			{
				fichier: 'ticket.ts',
				source: `id: 'ticket',\nlibelle: 'Dossier',\nmotDeCode: 'ticket',\nlibelleNouveau: 'Signaler une affaire',\nlibelleModifier: "Modifier le dossier",`,
			},
			{
				fichier: 'idee.ts',
				source: `id: 'idee',\nlibelle: 'Idée',\nlibelleNouveau: 'Nouvelle idée',\nlibelleModifier: "Modifier l'idée",`,
			},
		]),
		[
			{
				fichier: 'ticket.ts',
				libelle: 'Dossier',
				motDeCode: 'ticket',
				libelleNouveau: 'Signaler une affaire',
				libelleModifier: 'Modifier le dossier',
			},
			{
				fichier: 'idee.ts',
				libelle: 'Idée',
				motDeCode: undefined,
				libelleNouveau: 'Nouvelle idée',
				libelleModifier: "Modifier l'idée",
			},
		],
	);

	//  🔴 Le défaut d'origine : la SOURCE du bon mot affirmait le mauvais.
	verifier(
		'un libelle qui porte son propre mot de code est refusé',
		incoherencesDeclaration([
			{
				fichier: 'x.ts',
				libelle: 'Publication',
				motDeCode: 'publication',
				libelleNouveau: 'Nouvelle publication',
				libelleModifier: 'Modifier la publication',
			},
		]).length,
		1,
	);
	verifier(
		'un libelleNouveau qui ne nomme pas son entité est refusé',
		incoherencesDeclaration([
			{
				fichier: 'x.ts',
				libelle: 'Dossier',
				motDeCode: 'ticket',
				libelleNouveau: 'Signaler un problème',
				libelleModifier: 'Modifier le dossier',
			},
		]).length,
		1,
	);
	//  🔴 La nuance mesurée le 21/09 : un nom FORMEL et un nom d'USAGE sont deux
	//  noms justes. Sans mot de code, l'inclusion n'est pas exigée.
	verifier(
		'sans mot de code, un nom d’usage plus court passe',
		incoherencesDeclaration([
			{
				fichier: 'annonce.ts',
				libelle: 'Petite annonce',
				libelleNouveau: 'Déposer une annonce',
				libelleModifier: "Modifier l'annonce",
			},
		]),
		[],
	);
	verifier(
		'une déclaration cohérente passe',
		incoherencesDeclaration([
			{
				fichier: 'x.ts',
				libelle: 'Dossier',
				motDeCode: 'ticket',
				libelleNouveau: 'Nouveau dossier',
				libelleModifier: 'Modifier le dossier',
			},
		]),
		[],
	);

	//  L'ancien mot d'ÉCRAN se lit comme le mot de code (#3643).
	verifier(
		'l’ancien mot d’écran se lit dans la déclaration',
		vocabulaireDeclare([
			{ fichier: 't.ts', source: `libelle: 'Dossier',\nlibelleAbandonne: 'affaire',` },
		]).map((e) => e.libelleAbandonne),
		['affaire'],
	);
	verifier(
		'l’ancien mot d’écran est trouvé dans une clé de traduction',
		libellesFautifs("{$t('Nouvelle affaire')}", ['affaire']).length,
		1,
	);
	//  🔴 Une expression Svelte sur plusieurs lignes est du code : ses variables ne
	//  sont pas du texte lu (`{$t('…', {⏎ affaires: n })}`, `{#each … as affaire}`).
	verifier(
		'une expression sur plusieurs lignes n’est pas du texte affiché',
		texteVisibleFautif("<p>\n{$t('{n} dossiers', {\n\taffaires: n,\n})}\n</p>", ['affaire']),
		[],
	);
	verifier(
		'le texte autour d’une expression reste lu',
		texteVisibleFautif('<p>Une affaire {#if x}\n{x.affaire}\n{/if}</p>', ['affaire']).length,
		1,
	);

	//  Les libellés visibles — et ce qui n'en est pas un.
	verifier(
		'le bouton de création fautif est trouvé',
		libellesFautifs('<BoutonNouveau libelle="Nouvelle publication" />', ['publication']).map(
			(f) => f.porte,
		),
		['bouton de création'],
	);
	verifier(
		'le pluriel aussi',
		libellesFautifs('<SectionFormulaire titre="Réponses aux tickets" />', ['ticket']).length,
		1,
	);
	//  🔴 Le cas que `test_vocabulaire_affaire.py` déclarait insoluble : le mot
	//  est présent DEUX fois sur la ligne, en identifiant et en libellé.
	verifier(
		'un identifiant sur la même ligne n’est pas un libellé',
		libellesFautifs('{#each tickets as ticket}<Carte titre={ticket.titre} />', ['ticket']),
		[],
	);
	verifier(
		'un commentaire qui cite le mot ne compte pas',
		libellesFautifs('<!--  libelle="Nouvelle publication" est interdit -->', ['publication']),
		[],
	);
	verifier(
		'une exception déclarée passe',
		libellesFautifs(
			'<SectionFormulaire titre="Options de publication" />',
			['publication'],
			[{ texte: 'Options de publication' }],
		),
		[],
	);
	verifier(
		'le corrigé passe',
		libellesFautifs('<BoutonNouveau libelle="Nouvelle actualité" />', ['publication']),
		[],
	);
	//  🔴 Le corrigé le plus courant EST une expression : le libellé vient de la
	//  déclaration. Le signaler reviendrait à refuser le correctif.
	verifier(
		'une interpolation qui nomme la constante n’est pas un libellé',
		libellesFautifs("toast('success', `${TICKET.libelle} supprimée`)", ['ticket']),
		[],
	);
	verifier(
		'une expression qui lit la déclaration non plus',
		libellesFautifs(
			'titreBoite = modeEdition ? PUBLICATION.libelleModifier : PUBLICATION.libelleNouveau',
			['publication'],
		),
		[],
	);
	//  ⚠️ Mais le mot EN CLAIR à côté d'une interpolation compte toujours —
	//  sinon il suffirait d'interpoler n'importe quoi pour se rendre invisible.
	verifier(
		'le mot en clair à côté d’une interpolation compte',
		libellesFautifs("toast('success', `Ticket ${t.numero} créé`)", ['ticket']).length,
		1,
	);
	//  Cas zéro : sans mot de code déclaré, le contrôle ne mesure rien.
	verifier(
		'aucun mot de code → aucun relevé (et le cas zéro le dira)',
		libellesFautifs('<BoutonNouveau libelle="Nouvelle publication" />', []),
		[],
	);

	//  ════════════════════════════════════════════════════════════════════════
	//  LA PORTE DU TEXTE AFFICHÉ (#1123)
	//  ════════════════════════════════════════════════════════════════════════
	//
	//  🔴 Ces cas ne sont pas décoratifs : la première écriture de cette porte
	//  rendait un vert PARFAIT en ne refusant rien — un `\b` mal échappé dans un
	//  gabarit, et le motif cherchait un caractère « retour arrière ». Le
	//  contrôle a tourné sur 44 fautes réelles en annonçant « aucune ». Un
	//  contrôle se prouve sur le cas fautif avant de servir (socle 04 §2).
	//  L'INFOBULLE : la porte ajoutée le 21/09/2026, après « Modifier le ticket »
	//  resté sur le crayon de chaque carte.
	verifier(
		'le mot du modèle dans une infobulle est refusé',
		libellesFautifs('<button title="Modifier le ticket" />', ['ticket']).length,
		1,
	);
	verifier(
		'le mot du modèle dans un <p> est refusé',
		texteVisibleFautif("<p>Le dépôt d'un ticket vaut traçabilité.</p>", ['ticket']).length,
		1,
	);
	verifier(
		'le pluriel aussi',
		texteVisibleFautif('<h3>Catégories de tickets à revoir</h3>', ['ticket']).length,
		1,
	);
	//  Le balisage lui-même n'est pas du texte : sans cela, chaque `<Ticket …/>`
	//  crierait, et un contrôle qui crie sur du légitime finit désarmé.
	verifier(
		'un nom de composant ou une variable ne compte pas',
		texteVisibleFautif('<CarteTicket {ticket} on:maj={majTicket} />', ['ticket']),
		[],
	);
	//  ⚠️ Une balise de composant s'étend sur plusieurs lignes et porte des `>`
	//  dans ses attributs : le motif naïf `/<[^>]*>/` s'y arrête, et la fin de la
	//  balise repassait pour du texte affiché.
	verifier(
		'une balise multi-lignes à `>` dans un attribut reste du balisage',
		texteVisibleFautif(
			'<Bloc\n\tvisible={n > 1}\n\tidPrefixe="ticket"\n/>\n<p>rien à signaler</p>',
			['ticket'],
		),
		[],
	);
	//  Le commentaire d'en-tête d'un composant parle du MODÈLE, et c'est sa
	//  place : il documente le code, il ne s'affiche pas.
	verifier(
		'un commentaire HTML ne compte pas',
		texteVisibleFautif('<!--\n  CarteTicket — la carte d’un ticket.\n-->\n<p>Bonjour</p>', [
			'ticket',
		]),
		[],
	);
	verifier(
		'le contenu d’un <script> ne compte pas',
		texteVisibleFautif('<script>\n\tlet ticket = null;\n</script>\n<p>Bonjour</p>', ['ticket']),
		[],
	);
	//  Et l'exception déclarée passe — mais seulement elle.
	verifier(
		'une exception déclarée laisse passer sa ligne',
		texteVisibleFautif('<p>modifiable après publication</p>', ['publication'], EXCEPTIONS),
		[],
	);

	//  Les mots anglais d'interface (#1579) : `lib-mots-anglais.mjs` porte ses cas.
	casAnglais(verifier);

	const echecs = cas.filter((c) => !c.ok);
	if (echecs.length) {
		for (const c of echecs) {
			console.error(`\n✗ ${c.titre}\n  attendu : ${JSON.stringify(c.attendu)}`);
			console.error(`  obtenu  : ${JSON.stringify(c.obtenu)}`);
		}
		process.exit(1);
	}
	console.log(`\n✓ selftest : ${cas.length} cas, tous vérifiés.`);
	process.exit(0);
}
