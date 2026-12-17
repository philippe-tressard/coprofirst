// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-classe-relayee.mjs` (#3452) : une classe passée en prop
 * `classe="…"` à un composant prend le scope de CE composant ; stylée à plat chez
 * l'appelant, sa règle ne l'atteint jamais (01/09/2026).
 */
import { autotest } from './lib-autotest.mjs';

const appel = '<LibelleGroupe titre="Lots" classe="lot-checklist">x</LibelleGroupe>\n';

export function autotestClasseRelayee(verdict) {
	const { cas, fin } = autotest('lint:classe-relayee', verdict);
	cas(
		'le défaut de 2026 : stylée à plat chez l’appelant',
		{ fautives: ['lot-checklist'], nues: [], conformes: [] },
		`${appel}<style>\n.lot-checklist { display: flex; }\n</style>`,
	);
	cas(
		'bornée par une enveloppe, en `:global()` : conforme',
		{ fautives: [], nues: [], conformes: ['lot-checklist'] },
		`<div class="env">${appel}</div><style>\n.env :global(.lot-checklist) { display: flex; }\n.lot-checklist { gap: 0; }\n</style>`,
	);
	cas(
		'seulement en `:global()`, rien à plat : rien à dire',
		{ fautives: [], nues: [], conformes: [] },
		`${appel}<style>\n.env :global(.lot-checklist) { display: flex; }\n</style>`,
	);
	//  #3675 : un `:global()` NU fuit vers tout le site — l'en-tête le refusait, le code non.
	cas(
		'#3675 : à plat ET en `:global()` nu, refusé',
		{ fautives: ['lot-checklist'], nues: ['lot-checklist'], conformes: [] },
		`${appel}<style>\n.lot-checklist { gap: 0; }\n:global(.lot-checklist) { display: flex; }\n</style>`,
	);
	cas(
		'#3675 : en `:global()` nu seulement, refusé aussi',
		{ fautives: [], nues: ['lot-checklist'], conformes: [] },
		`${appel}<style>\n:global(.lot-checklist) { display: flex; }\n</style>`,
	);
	cas(
		'#3675 : nu dans un `@media`, refusé',
		{ fautives: [], nues: ['lot-checklist'], conformes: [] },
		`${appel}<style>\n@media (max-width: 600px) {\n\t:global(.lot-checklist) { display: block; }\n}\n</style>`,
	);
	cas(
		'#3675 : nu après une virgule, refusé',
		{ fautives: [], nues: ['lot-checklist'], conformes: [] },
		`${appel}<style>\n.env h2, :global(.lot-checklist) { margin: 0; }\n</style>`,
	);
	//  Un ancêtre lui-même en `:global()` n'est pas scopé : il ne borne rien.
	cas(
		'#3675 : borné par un ancêtre en `:global()`, refusé',
		{ fautives: ['lot-checklist'], nues: ['lot-checklist'], conformes: [] },
		`${appel}<style>\n.lot-checklist { gap: 0; }\n:global(.theme) :global(.lot-checklist) { display: flex; }\n</style>`,
	);
	cas(
		'un ancêtre scopé devant un `:global()` : conforme',
		{ fautives: [], nues: [], conformes: [] },
		`<div class="env">${appel}</div><style>\n:global(.theme) .env :global(.lot-checklist) { display: flex; }\n</style>`,
	);
	cas(
		'borné par un combinateur d’enfant : conforme',
		{ fautives: [], nues: [], conformes: [] },
		`<div class="env">${appel}</div><style>\n.env > :global(.lot-checklist) { display: flex; }\n</style>`,
	);
	cas(
		'après une virgule ou un combinateur, c’est encore à plat',
		{ fautives: ['lot-checklist'], nues: [], conformes: [] },
		`${appel}<style>\nh2,.lot-checklist { margin: 0; }\n</style>`,
	);
	cas(
		'plusieurs classes dans la prop : chacune examinée',
		{ fautives: ['b'], nues: [], conformes: [] },
		'<X classe="a b" /><style>\n.b { color: red; }\n</style>',
	);
	cas(
		'un préfixe homonyme (`.lot-checklist-titre`) n’est pas la classe',
		{ fautives: [], nues: [], conformes: [] },
		`${appel}<style>\n.lot-checklist-titre { font-weight: 600; }\n</style>`,
	);
	cas(
		'la classe dans le balisage seulement : le style seul compte',
		{ fautives: [], nues: [], conformes: [] },
		`${appel}<p class="lot-checklist">y</p>`,
	);
	cas(
		'la règle MONTRÉE dans le balisage (un exemple affiché) n’est pas du style',
		{ fautives: [], nues: [], conformes: [] },
		`${appel}<code>\n.lot-checklist { display: flex; }\n</code>`,
	);
	cas(
		'une règle commentée ne compte pas',
		{ fautives: [], nues: [], conformes: [] },
		`${appel}<style>\n/* .lot-checklist { display: flex; } */\n</style>`,
	);
	cas(
		'une prop calculée (`classe={x}`) n’est pas lisible : non examinée',
		{ fautives: [], nues: [], conformes: [] },
		'<X classe={c} /><style>\n.c { color: red; }\n</style>',
	);
	fin();
}
