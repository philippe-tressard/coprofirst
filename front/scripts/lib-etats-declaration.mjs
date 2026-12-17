// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * lib-etats-declaration.mjs — les décisions de `check-etats.mjs` (R4 du cadre #430),
 * sorties en fonctions PURES pour son `--selftest` (#3452).
 *
 * Module IMPORTÉ : il ne lit ni fichier ni `process.argv`. Le contrôle lit les sources
 * et ce module dit ce qui s'écarte, dans les mots du contrôle :
 *   - `ecartsDeclaration` : une entité — ses sections, dans l'ordre du cadre ;
 *     `objet` ou `sansObjet` ; toute divergence motivée, `api` avec son ticket ;
 *   - `ecartsConsommateur` : un écran — les props de `ChampsCommuns` gouvernées par
 *     `sectionPresente`, l'état et la section cités qui existent, les intitulés ;
 *   - `fautesDePliage` : obligatoire → déplié, facultatif → plié, ou son exception.
 *
 * `check-etats.mjs` passait la saturation (496 lignes) : c'est la même réponse que
 * `lib-etats-evolution.mjs` — une notion distincte, au bon endroit.
 */
import { balisesOuvrantes } from './lib-balises.mjs';

//  🔴 `categorie` est entré le 21/09/2026 (#1095) : une section que la CATÉGORIE
//  de l'objet n'appelle pas — l'Équipement et l'Intervenant ne concernent que le
//  bâti. Distinct de `sansObjet` (« cet objet ne porte jamais la notion ») et
//  d'`api` (« on ne sait pas encore le faire », donc une dette avec son ticket).
export const MOTIFS_ADMIS = ['geste', 'hérité', 'categorie', 'api'];

/**  Les six sections que `ChampsCommuns` sait rendre, et le nom de la prop qui
 *   les ouvre. Ce sont elles qui doivent passer par `sectionPresente`. */
export const PROPS_SECTION = {
	avecPerimetre: 'perimetre',
	avecDestinataires: 'destinataires',
	avecDescription: 'description',
	//  Deux props pour UNE section depuis #1095 : l'objet garde deux réservoirs
	//  — des URLs de photos, des entités `Document` — parce que le SERVEUR les
	//  distingue, mais l'écran n'en rend qu'une section. Les deux doivent donc
	//  passer par `sectionPresente('pieces_jointes')`.
	avecPhotos: 'pieces_jointes',
	avecDocuments: 'pieces_jointes',
	avecDiffusion: 'diffusion',
};

/** Les écarts d'une entité déclarée (`court` : son fichier, `nom` : sa constante). */
export function ecartsDeclaration(court, nom, decl, ORDRE) {
	const echecs = [];
	const echec = (m) => echecs.push(m);
	const ids = (decl.sections ?? []).map((s) => s.id);
	if (ids.length !== ORDRE.length || ids.some((id, i) => id !== ORDRE[i])) {
		echec(
			`${court} (${nom}) — les sections ne sont pas celles de SECTIONS_ORDRE, dans son ordre.\n` +
				`      déclarées : ${ids.join(' · ') || '(aucune)'}\n` +
				`      attendues : ${ORDRE.join(' · ')}`,
		);
		return echecs;
	}

	for (const s of decl.sections) {
		const ou = `${court} (${nom} › ${s.id})`;
		if (!s.objet && !s.sansObjet) {
			echec(`${ou} — ni \`objet\` ni \`sansObjet\` : on ne sait pas ce que porte la section.`);
		}
		if (s.sansObjet && s.absente) {
			echec(
				`${ou} — \`sansObjet\` ET \`absente\` : une notion que l'entité n'a pas ne diverge de rien. ` +
					'Choisir.',
			);
		}
		for (const [etat, div] of Object.entries(s.absente ?? {})) {
			if (!div || typeof div !== 'object') {
				echec(`${ou} — divergence illisible pour l'état « ${etat} ».`);
				continue;
			}
			if (!div.motif) {
				echec(
					`${ou} — ABSENTE en « ${etat} » SANS MOTIF. R4 : toute divergence entre deux états ` +
						`se déclare avec son motif (${MOTIFS_ADMIS.join(' · ')}).`,
				);
				continue;
			}
			if (!MOTIFS_ADMIS.includes(div.motif)) {
				echec(
					`${ou} — motif « ${div.motif} » inconnu pour l'état « ${etat} ». ` +
						`Quatre motifs, quatre seulement : ${MOTIFS_ADMIS.join(' · ')}.`,
				);
			}
			if (!div.explication || !String(div.explication).trim()) {
				echec(
					`${ou} — divergence en « ${etat} » sans \`explication\` : un motif nu ne se relit pas.`,
				);
			}
			if (div.motif === 'api' && !/^#\d+$/.test(String(div.ticket ?? ''))) {
				echec(
					`${ou} — motif \`api\` en « ${etat} » SANS TICKET. C'est un marqueur de DETTE, jamais ` +
						"de conception : il doit citer l'issue qui la fera tomber (forme « #431 »).",
				);
			}
		}
	}
	return echecs;
}

/**
 * Les écarts d'un écran qui consomme une déclaration : `texte` est son source,
 * attributs traduits en clair et commentaires retirés.
 */
export function ecartsConsommateur(
	court,
	texte,
	{ estPointEntree, nomsEntites, ORDRE, titresAdmis },
) {
	const echecs = [];
	const echec = (m) => echecs.push(m);
	// 5. les six sections de `ChampsCommuns` passent par `sectionPresente`
	for (const [prop, id] of Object.entries(estPointEntree ? {} : PROPS_SECTION)) {
		//  🔴 Un fichier qui DÉCLARE la prop ne la pose pas : il la reçoit, et c'est
		//  son appelant qui doit la gouverner — vérifié chez lui, comme pour le
		//  point d'entrée ci-dessus.
		//
		//  ⚠️ Sans cette règle, `SectionsPiecesJointes` a été refusé le 21/09/2026
		//  pour ses PROPRES `{#if avecPhotos}`, le jour où il a importé
		//  `SECTIONS_LIBELLE` — donc le jour où il a CESSÉ de recopier un libellé
		//  que la table déclare. Le contrôle punissait la centralisation qu'il
		//  réclame. C'est la forme générale de l'exception d'`EvolForm` : elle se
		//  lit dans le fichier, et ne nomme personne.
		if (texte.includes('export let ' + prop)) continue;
		const re = new RegExp(`\\b${prop}\\b(\\s*=\\s*\\{([^}]*)\\})?`, 'g');
		let m;
		while ((m = re.exec(texte))) {
			if (!m[1]) {
				echec(
					`${court} — \`${prop}\` est posée en dur (section toujours rendue). ` +
						`Elle doit être gouvernée par la déclaration : ${prop}={sectionPresente(…, '${id}')}.`,
				);
				continue;
			}
			const expr = m[2];
			if (!expr.includes('sectionPresente(') || !expr.includes(`'${id}'`)) {
				echec(
					`${court} — \`${prop}\` est gouvernée par « ${expr.trim()} », hors déclaration. ` +
						`R4 : la présence d'une section se DÉCLARE, avec son motif — ` +
						`attendu \`sectionPresente(<ENTITE>, <état>, '${id}')\`.`,
				);
			}
		}
	}

	// 7. l'état et la section cités doivent exister
	for (const m of texte.matchAll(
		/sectionPresente\(\s*([A-Za-z_$][\w$]*)\s*,\s*([^,]+),\s*'([^']+)'\s*\)/g,
	)) {
		if (!ORDRE.includes(m[3])) {
			echec(`${court} — \`sectionPresente(…, '${m[3]}')\` : section inconnue du cadre.`);
		}
		if (!estPointEntree && nomsEntites.size && !nomsEntites.has(m[1])) {
			echec(`${court} — \`sectionPresente(${m[1]}, …)\` : ce n'est pas une entité déclarée.`);
		}
	}

	// 6. les intitulés de section
	//  ⚠️ `SectionDescription` (prop `titre`) et `SectionTitre` (prop `libelle`)
	//  n'étaient PAS lus jusqu'au 27/09/2026 : en déclarant la FAQ, un intitulé
	//  « Réponse » falsifié passait au vert (#1329). Les deux composants portent
	//  pourtant une section du cadre, et leur intitulé est aussi libre qu'ailleurs.
	const attribut = (nom, champ) =>
		balisesOuvrantes(texte, nom)
			.map(({ balise }) => balise.match(new RegExp(`\\b${champ}="([^"]*)"`)))
			.filter(Boolean);
	const intitules = [
		...attribut('Section(?:Formulaire|Lecture|Description)', 'titre'),
		...attribut('SectionTitre', 'libelle'),
	];
	for (const m of intitules) {
		const titre = m[1].trim();
		if (titre && !titresAdmis.has(titre)) {
			echec(
				`${court} — intitulé de section « ${titre} » absent de la déclaration. ` +
					"R3 : le libellé est le même d'un formulaire à l'autre — le nommer dans " +
					'`SECTIONS_LIBELLE` ou dans le `titreEcran` de la section.',
			);
		}
	}
	return echecs;
}

/**
 * LE PLIAGE — un 3e état de présence, et sa règle (#1095, 21/09/2026). La règle est
 * CALCULÉE, pas déclarée : obligatoire → déplié · facultatif → plié. Un pliage qui
 * s'en écarte exige `exceptionPliage`, et l'on refuse dans les DEUX sens : une
 * exception qui ne sert plus est aussi grave qu'une exception qui manque.
 */
export function fautesDePliage(entites) {
	const fautesPliage = [];
	for (const { nom, decl } of entites) {
		for (const sec of decl.sections ?? []) {
			if (sec.sansObjet) continue;
			const conforme = sec.requis ? !sec.pliee : !!sec.pliee;
			const exception = String(sec.exceptionPliage ?? '').trim();
			if (!conforme && !exception) {
				fautesPliage.push(
					`${nom} · ${sec.id} — ${sec.requis ? 'obligatoire mais PLIÉE' : 'facultative mais DÉPLIÉE'}, ` +
						'sans `exceptionPliage`. La règle est : obligatoire → déplié, facultatif → plié.',
				);
			}
			if (conforme && exception) {
				fautesPliage.push(
					`${nom} · ${sec.id} — \`exceptionPliage\` déclarée alors que le pliage SUIT la règle. ` +
						'Une exception qui ne sert plus couvre le défaut suivant : la retirer.',
				);
			}
		}
	}
	return fautesPliage;
}
