// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-geste-edition.mjs` (#3452) : ses six règles, chacune sur un
 * source fautif d'abord, puis sur les formes qu'elle laisse passer. Une faute se
 * résume à `règle:ligne` — le texte du remède est celui du contrôle.
 */
import { autotest } from './lib-autotest.mjs';

/** `n` lignes neutres : de quoi éloigner deux rendus au-delà de l'écart permis (200). */
const remplir = (n) => '<p>…</p>\n'.repeat(n);

export function autotestGesteEdition(regles) {
	const essais = {
		A: (src) => regles.regleA(src).map((f) => `${f.regle}:${f.ligne}`),
		B: (src) => regles.regleB(src).map((f) => `${f.regle}:${f.ligne}`),
		C: (src) => regles.regleC(src).map((f) => `${f.regle}:${f.ligne}`),
		D: (src) => {
			const { defile, fautes } = regles.regleD(src);
			return { defile, fautes: fautes.map((f) => `${f.regle}:${f.ligne}`) };
		},
		E: (src) => regles.regleE(src),
		F: (src) => regles.regleF(src).map((f) => `${f.regle}:${f.ligne}`),
	};
	const { cas, fin } = autotest('lint:geste-edition', (regle, src) => essais[regle](src));

	//  A. Le crayon seul.
	cas('A : « ✏️ Modifier », refusé', ['A:2'], 'A', '<div>\n<button>✏️ Modifier</button>');
	cas('A : l’entité HTML du crayon, refusée', ['A:1'], 'A', '<b>&#x270F;&#xFE0F; Modifier</b>');
	cas('A : le crayon seul, sens en `title`', [], 'A', '<b title="Modifier">✏️</b>');

	//  B. Un formulaire, un endroit.
	const deuxRendus = (second) => `<FormulaireBail />\n${remplir(210)}${second}\n`;
	cas('B : deux rendus à 211 lignes, refusé', ['B:212'], 'B', deuxRendus('<FormulaireBail />'));
	cas('B : le second porte une `cle`, permis', [], 'B', deuxRendus('<FormulaireBail cle={id} />'));
	cas('B : deux rendus proches, permis', [], 'B', '<FormulaireBail />\n<FormulaireBail />\n');

	//  C. Un identifiant d'édition ne gouverne qu'un rendu.
	const gouverne = '{#if editLotId}\n\t<FormulaireLot />\n{/if}\n';
	cas(
		'C : le même identifiant confié ailleurs, refusé',
		['C:1'],
		'C',
		`${gouverne}<Carte\n\t{editLotId}\n/>`,
	);
	cas(
		'C : confié par son nom, refusé',
		['C:1'],
		'C',
		`${gouverne}<Carte\n\teditLotId={editLotId}\n/>`,
	);
	cas('C : un seul rendu, permis', [], 'C', gouverne);
	cas(
		'C : le bloc ne rend aucun formulaire, permis',
		[],
		'C',
		'{#if editLotId}\n<p />\n{/if}\n<Carte\n\t{editLotId}\n/>',
	);

	//  D. Le formulaire ne défile que s'il porte une `cle`.
	const defile = 'function ramener() { amenerEnVue(el); }\n$: if (cle !== undefined) ramener();\n';
	cas(
		'D : `ramener()` hors garde, refusé',
		{ defile: true, fautes: ['D:3'] },
		'D',
		`${defile}onMount(() => ramener());\n`,
	);
	cas('D : gardé par la `cle`, permis', { defile: true, fautes: [] }, 'D', defile);
	cas(
		'D : cité en commentaire, permis',
		{ defile: true, fautes: [] },
		'D',
		`${defile}// ramener() au montage\n`,
	);
	cas('D : ne défile plus du tout, cas zéro', { defile: false, fautes: [] }, 'D', '<div />');

	//  E. La correction ne s'ouvre pas dans une fenêtre.
	cas('E : `<Modale edition>`, refusé', [2], 'E', '<p />\n<Modale edition titre="x">y</Modale>');
	cas('E : `edition={vrai}`, refusé', [1], 'E', '<Modale edition={true}>y</Modale>');
	cas('E : dans un commentaire, permis', [], 'E', '<!-- <Modale edition> retirée -->');
	cas('E : citée entre accents graves, permis', [], 'E', 'la `<Modale edition>` a disparu');
	cas('E : une modale de confirmation, permise', [], 'E', '<Modale titre="Confirmer">y</Modale>');
	cas('E : `editionnable` n’est pas `edition`', [], 'E', '<Modale editionnable>y</Modale>');

	//  F. Le formulaire s'ouvre LOIN du geste qui le déclenche.
	const loin = (balise) => `ouvrir = true;\n${remplir(210)}{#if ouvrir}\n\t${balise}\n{/if}\n`;
	cas('F : rendu à 212 lignes du geste, refusé', ['F:213'], 'F', loin('<FormulaireBail />'));
	cas('F : `cle="…"` sur le rendu, permis', [], 'F', loin('<FormulaireBail cle="bail" />'));
	cas('F : `cle={…}` sur le rendu, permis', [], 'F', loin('<FormulaireBail cle={id} />'));
	cas(
		'F : rendu près du geste, permis',
		[],
		'F',
		'ouvrir = true;\n{#if ouvrir}\n\t<FormulaireBail />\n{/if}\n',
	);
	fin();
}
