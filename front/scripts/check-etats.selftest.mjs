// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-etats.mjs` (#3452) : les décisions de `lib-etats-declaration`
 * — une entité et ses divergences (R4), un écran et ses sections, le pliage — chacune
 * sur un cas fautif d'abord. Un écart se résume au mot qui le distingue.
 */
import { autotest } from './lib-autotest.mjs';

/** Le mot qui distingue chaque écart ; l'ordre compte (« section inconnue » avant « inconnu »). */
const MOTS = [
	'SECTIONS_ORDRE',
	'ni `objet`',
	'`sansObjet` ET `absente`',
	'divergence illisible',
	'SANS MOTIF',
	'section inconnue',
	'inconnu pour',
	'sans `explication`',
	'SANS TICKET',
	'posée en dur',
	'hors déclaration',
	'pas une entité déclarée',
	'intitulé de section',
	'obligatoire mais PLIÉE',
	'facultative mais DÉPLIÉE',
	'SUIT la règle',
];
const etiquettes = (ecarts) => ecarts.map((e) => MOTS.find((m) => e.includes(m)) ?? e);

const ORDRE = ['titre', 'perimetre', 'description'];
const section = (id, plus = {}) => ({ id, objet: 'x', ...plus });
const entite = (...sections) => ({ sections });
const sain = () => entite(section('titre'), section('perimetre'), section('description'));
const avec = (id, plus) => entite(...ORDRE.map((i) => section(i, i === id ? plus : {})));
const divergence = (div) => avec('perimetre', { absente: { edition: div } });
const explique = { explication: 'un acte qui n’a pas lieu en correction' };

const CONTEXTE = {
	estPointEntree: false,
	nomsEntites: new Set(['TICKET']),
	ORDRE,
	titresAdmis: new Set(['Titre', 'Périmètre']),
};

export function autotestEtats({ ecartsDeclaration, ecartsConsommateur, fautesDePliage }) {
	const essais = {
		decl: (decl) => etiquettes(ecartsDeclaration('entites/ticket.ts', 'TICKET', decl, ORDRE)),
		ecran: (texte, contexte = CONTEXTE) =>
			etiquettes(ecartsConsommateur('routes/x.svelte', texte, contexte)),
		pliage: (decl) => etiquettes(fautesDePliage([{ nom: 'TICKET', decl }])),
	};
	const { cas, fin } = autotest('lint:etats', (nom, ...args) => essais[nom](...args));

	//  Une entité déclarée.
	cas(
		'sections dans le désordre : refusé',
		['SECTIONS_ORDRE'],
		'decl',
		entite(section('perimetre'), section('titre'), section('description')),
	);
	cas(
		'une section manquante : refusé',
		['SECTIONS_ORDRE'],
		'decl',
		entite(section('titre'), section('perimetre')),
	);
	cas(
		'ni `objet` ni `sansObjet` : refusé',
		['ni `objet`'],
		'decl',
		avec('titre', { objet: undefined }),
	);
	cas(
		'`sansObjet` ET `absente` : refusé',
		['`sansObjet` ET `absente`'],
		'decl',
		avec('titre', {
			objet: undefined,
			sansObjet: 'jamais',
			absente: { edition: { motif: 'geste', ...explique } },
		}),
	);
	cas('divergence sans motif : refusé', ['SANS MOTIF'], 'decl', divergence({ ...explique }));
	cas(
		'motif hors des quatre : refusé',
		['inconnu pour'],
		'decl',
		divergence({ motif: 'trace', ...explique }),
	);
	cas(
		'motif sans explication : refusé',
		['sans `explication`'],
		'decl',
		divergence({ motif: 'geste', explication: '  ' }),
	);
	cas(
		'motif `api` sans ticket : refusé',
		['SANS TICKET'],
		'decl',
		divergence({ motif: 'api', ...explique, ticket: '431' }),
	);
	cas('divergence illisible : refusé', ['divergence illisible'], 'decl', divergence('geste'));
	cas(
		'motif `api` avec son ticket : permis',
		[],
		'decl',
		divergence({ motif: 'api', ...explique, ticket: '#431' }),
	);
	cas(
		'motif `categorie` expliqué : permis',
		[],
		'decl',
		divergence({ motif: 'categorie', ...explique }),
	);
	cas('entité saine', [], 'decl', sain());

	//  Un écran qui consomme la déclaration.
	cas(
		'prop de section posée en dur : refusé',
		['posée en dur'],
		'ecran',
		'<ChampsCommuns avecPerimetre />',
	);
	cas(
		'prop gouvernée hors déclaration : refusé',
		['hors déclaration'],
		'ecran',
		'<ChampsCommuns avecPerimetre={!modeEdition} />',
	);
	cas(
		'`sectionPresente` sur une autre section : refusé',
		['hors déclaration'],
		'ecran',
		"<ChampsCommuns avecPerimetre={sectionPresente(TICKET, etat, 'description')} />",
	);
	cas(
		'section inconnue du cadre : refusé',
		['section inconnue'],
		'ecran',
		"{sectionPresente(TICKET, etat, 'photos')}",
	);
	cas(
		'une entité non déclarée : refusé',
		['pas une entité déclarée'],
		'ecran',
		"{sectionPresente(BAIL, etat, 'titre')}",
	);
	cas(
		'intitulé hors déclaration : refusé',
		['intitulé de section'],
		'ecran',
		'<SectionFormulaire titre="Lieu">…</SectionFormulaire>',
	);
	cas(
		'intitulé de `SectionTitre` lu aussi : refusé',
		['intitulé de section'],
		'ecran',
		'<SectionTitre libelle="Objet" />',
	);
	cas(
		'prop gouvernée par la déclaration : permis',
		[],
		'ecran',
		"<ChampsCommuns avecPerimetre={sectionPresente(TICKET, etat, 'perimetre')} />",
	);
	cas(
		'`avecPhotos` relève des pièces jointes : refusé hors elles',
		['hors déclaration'],
		'ecran',
		"<ChampsCommuns avecPhotos={sectionPresente(TICKET, etat, 'perimetre')} />",
	);
	cas(
		'un fichier qui DÉCLARE la prop la reçoit : permis',
		[],
		'ecran',
		'<script>export let avecPerimetre = true;</script>{#if avecPerimetre}…{/if}',
	);
	cas(
		'le point d’entrée `EvolForm` ne nomme pas d’entité : permis',
		[],
		'ecran',
		"{sectionPresente(entite, 'evolution', 'titre')}",
		{ ...CONTEXTE, estPointEntree: true },
	);
	cas(
		'intitulé déclaré : permis',
		[],
		'ecran',
		'<SectionFormulaire titre="Périmètre">…</SectionFormulaire>',
	);

	//  Le pliage.
	cas(
		'obligatoire mais pliée : refusé',
		['obligatoire mais PLIÉE'],
		'pliage',
		entite(
			section('titre', { requis: true, pliee: true }),
			section('perimetre', { pliee: true }),
			section('description', { pliee: true }),
		),
	);
	cas(
		'facultative mais dépliée : refusé',
		['facultative mais DÉPLIÉE'],
		'pliage',
		entite(
			section('titre', { requis: true }),
			section('perimetre'),
			section('description', { pliee: true }),
		),
	);
	cas(
		'exception sur un pliage conforme : refusé',
		['SUIT la règle'],
		'pliage',
		entite(
			section('titre', { requis: true, exceptionPliage: 'pourquoi pas' }),
			section('perimetre', { pliee: true }),
			section('description', { pliee: true }),
		),
	);
	cas(
		'écart déclaré par `exceptionPliage` : permis',
		[],
		'pliage',
		entite(
			section('titre', { requis: true, pliee: true, exceptionPliage: 'arbitré' }),
			section('perimetre', { pliee: true }),
			section('description', { pliee: true }),
		),
	);
	cas(
		'section `sansObjet` : hors règle',
		[],
		'pliage',
		entite(
			section('titre', { requis: true }),
			section('perimetre', { pliee: true }),
			section('description', { objet: undefined, sansObjet: 'jamais' }),
		),
	);
	cas(
		'obligatoire dépliée, facultatives pliées : conforme',
		[],
		'pliage',
		entite(
			section('titre', { requis: true }),
			section('perimetre', { pliee: true }),
			section('description', { pliee: true }),
		),
	);
	fin();
}
