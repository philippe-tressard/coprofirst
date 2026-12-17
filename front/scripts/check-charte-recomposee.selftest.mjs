// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-charte-recomposee.mjs` (#3452) : un écran ne redéclare pas une
 * propriété qu'une classe de la charte déclare déjà (#607) — son style scopé gagne, et
 * l'écran rend autrement sans que personne l'ait décidé.
 */
import { autotest } from './lib-autotest.mjs';

const CHARTE = `.pill { border: 1px solid; font-size: .8rem; }
.tabs button { color: grey; border-bottom: 2px solid transparent; }
@media (max-width: 600px) { .pill { font-size: .7rem; } .mobile-seul { gap: 0; } }`;

export function autotestCharteRecomposee({ classeSeule, charteDe, confronter }) {
	const charte = charteDe(CHARTE);
	const essais = {
		cle: classeSeule,
		charte: (css) =>
			Object.fromEntries([...charteDe(css)].map(([n, d]) => [n, Object.fromEntries(d)])),
		ecarts: (style) => confronter(charte, style),
	};
	const { cas, fin } = autotest('lint:charte', (nom, ...args) => essais[nom](...args));
	//  La clé de comparaison : la classe seule, ou un descendant par sa balise.
	cas('la classe seule', 'pill', 'cle', ' .pill ');
	cas('un descendant par sa balise (30/08/2026)', 'tabs button', 'cle', '.tabs button');
	cas('un modificateur est un ÉTAT : hors champ', null, 'cle', '.pill.compacte');
	cas('un sélecteur qualifié : hors champ', null, 'cle', '.form-grid .field');
	cas('une pseudo-classe : hors champ', null, 'cle', '.pill:hover');
	//  La charte est lue hors `@media` : la valeur de BASE fait référence.
	cas(
		'la valeur mobile ne remplace pas la base',
		{ pill: { border: '1px solid', 'font-size': '.8rem' } },
		'charte',
		'.pill { border: 1px solid; font-size: .8rem; }\n@media (max-width: 1px) { .pill { font-size: .7rem; } }',
	);
	//  La confrontation d'un `<style>` d'écran.
	cas(
		'#607 : `.pill` recomposée',
		{ lues: 1, ecarts: [{ nom: 'pill', redites: [['font-size', '.9rem', '.8rem']] }] },
		'ecarts',
		'.pill { font-size: .9rem; }',
	);
	cas(
		'une redite IDENTIQUE reste refusée',
		{ lues: 1, ecarts: [{ nom: 'pill', redites: [['border', '1px solid', '1px solid']] }] },
		'ecarts',
		'.pill { border: 1px solid; }',
	);
	cas(
		'l’onglet actif disparu (30/08/2026) : `.tabs button` recomposé',
		{ lues: 1, ecarts: [{ nom: 'tabs button', redites: [['color', 'black', 'grey']] }] },
		'ecarts',
		'.tabs button { color: black; }',
	);
	cas(
		'n’ajouter que du neuf : permis',
		{ lues: 1, ecarts: [] },
		'ecarts',
		'.pill { overflow: hidden; }',
	);
	cas(
		'une variation responsive : permise',
		{ lues: 0, ecarts: [] },
		'ecarts',
		'@media (max-width: 600px) { .pill { font-size: 1rem; } }',
	);
	cas(
		'une classe hors charte : non comptée',
		{ lues: 0, ecarts: [] },
		'ecarts',
		'.locale { font-size: 1rem; }',
	);
	cas(
		'une classe qui n’existe qu’en `@media` dans la charte : hors charte',
		{ lues: 0, ecarts: [] },
		'ecarts',
		'.mobile-seul { gap: 1px; }',
	);
	cas(
		'dans une liste de sélecteurs, chaque membre est confronté',
		{ lues: 1, ecarts: [{ nom: 'pill', redites: [['border', 'none', '1px solid']] }] },
		'ecarts',
		'h2, .pill { border: none; }',
	);
	fin();
}
