#!/usr/bin/env node
/**
 *  Un PDF composé à la demande se demande par `#lib/ouverture-pdf` : le sablier
 *  clignote sur son bouton pendant la préparation, puis il s'ouvre (#4099).
 *
 *  ## Pourquoi (26/12/2026)
 *
 *  Demandé par l'utilisateur : « le bouton de génération de PDF, le faire clignoter
 *  comme pour l'IA pour dire à l'utilisateur qu'il est en préparation ». Neuf
 *  boutons menaient à un PDF de trois façons : un lien vers un onglet blanc (guide,
 *  consignes), un lien `download` muet (fiches), un bouton grisé qui téléchargeait
 *  (comptes rendus). Un lien suivi par le navigateur ne dit jamais qu'il travaille :
 *  c'est la forme qui reviendrait d'elle-même au prochain PDF.
 *
 *  ## Ce qu'il refuse
 *
 *  1. un `<a>` dont l'adresse dit « pdf » sans `aria-busy` : personne ne le suit ;
 *  2. `enregistrerFichier` appelé par un écran : un PDF s'ouvre, il ne se télécharge
 *     pas à la main (l'export JSON de la télémétrie est déclaré) ;
 *  3. un écran qui appelle `ouverturePdf()` sans montrer `<IconeAttente` : l'attente
 *     existe et ne se voit pas.
 *
 *  Ce qu'il ne voit pas : un lien dont l'adresse ne dit pas « pdf » (les consignes —
 *  `lint:lien-consignes` les tient dans un seul composant).
 *
 *  Lancer : node scripts/check-attente-pdf.mjs [--selftest]
 */
import { controler } from './lib-source-unique.mjs';
import { neutraliserCommentaires } from './lib-commentaires.mjs';
import { balisageSeul } from './lib-analyse-styles.mjs';
import { balisesOuvrantes, ligneDe } from './lib-balises.mjs';

/**  Les exceptions, NOMMÉES avec leur raison — et qui doivent servir. */
const EXCEPTIONS = {
	'src/lib/components/HistoriqueAnnoncesHall.svelte':
		'l’affiche est composée à la création et rangée : son lien rend un fichier, sans attente',
	'src/lib/components/TelemetrieRGPD.svelte': 'un export JSON, pas un PDF',
	'src/routes/(app)/faq/+page.svelte':
		'le lien est un mot de la phrase : PhraseBalisee montre le sablier (`enCours`)',
	'src/lib/components/reporting/VueSuiviAffaires.svelte':
		'le bouton est dans la barre du parent : OngletReporting montre le sablier (`exportEnCours`)',
};

const LIEN_PDF = /\bhref=\{[^}]*pdf[^}]*\}/i;

/** Les lignes fautives d'une source. PURE. */
export function fautes(texte) {
	const lignes = new Set();
	const nu = balisageSeul(texte);
	for (const a of balisesOuvrantes(nu, 'a'))
		if (LIEN_PDF.test(a.balise) && !/\baria-busy\b/.test(a.balise))
			lignes.add(ligneDe(nu, a.index));
	const code = neutraliserCommentaires(texte);
	const montre = /<IconeAttente\b/.test(code);
	code.split('\n').forEach((l, i) => {
		if (/\benregistrerFichier\(/.test(l)) lignes.add(i + 1);
		if (/=\s*ouverturePdf\(\)/.test(l) && !montre) lignes.add(i + 1);
	});
	return [...lignes].sort((a, b) => a - b);
}

process.exit(
	controler({
		extensions: ['.svelte', '.ts'],
		sources: ['src/lib/ouverture-pdf.ts', 'src/lib/fichiers.ts'],
		exceptions: EXCEPTIONS,
		fautes,
		cas: [
			//  🔴 Les trois formes d'avant.
			['<a href={manuel.pdfUrl($langue)} target="_blank">Guide PDF</a>', 1],
			['<a class="btn" href={urlPdf} download>Exporter en PDF</a>', 1],
			['<script>enregistrerFichier(await pointsConseil.pdf(1), "cr.pdf");</script>', 1],
			//  L'attente suivie, jamais montrée.
			['<script>const pdf = ouverturePdf();</script>\n<button>PDF</button>', 1],
			//  Les formes attendues.
			['<a href={urlPdf} aria-busy={$pdf.has(urlPdf)}>Exporter en PDF</a>', 0],
			[
				'<script>const pdf = ouverturePdf();</script>\n<button><IconeAttente enCours={x} /></button>',
				0,
			],
			//  Un autre lien, et un commentaire qui cite la forme refusée.
			['<a href={document.url}>Contrat</a>', 0],
			['<!-- <a href={urlPdf} download> -->', 0],
		],
		ok: 'PDF composés à la demande : l’attente se voit, par ouverture-pdf seul',
		ko: 'PDF demandé(s) sans dire qu’ils se préparent',
		conseil:
			'→ const pdf = ouverturePdf(); <a href={x} aria-busy={$pdf.has(x)} ' +
			'on:click={(e) => pdf.suivre(e, x)}><IconeAttente enCours={$pdf.has(x)}>…</IconeAttente> …</a>',
	}),
);
