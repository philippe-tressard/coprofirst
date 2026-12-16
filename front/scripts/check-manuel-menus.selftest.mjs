// SPDX-FileCopyrightText: 2026 Philippe Tressard
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * L'autotest de `check-manuel-menus.mjs` (#3452) : ce que le manuel annonce des menus
 * — quels écrans, pour quel public — contre ce que les pages déclarent, et le menu qui
 * ne raisonne sur aucun rôle. Chaque cas part d'un état sain et n'en change qu'une
 * chose ; l'erreur attendue se nomme par sa nature, pas par sa phrase.
 */
import { autotest } from './lib-autotest.mjs';

const NATURES = [
	[/le manuel ne le cite pas/, 'menu non cité'],
	[/ne déclare pas son public/, 'public non déclaré'],
	[/le manuel annonce « /, 'public divergent'],
	[/qui n'existe pas dans pages\.ts/, 'route inconnue'],
	[/^Nav\.svelte écrit/, 'rôle dans le menu'],
	[/ne filtre plus le menu/, 'menu non filtré'],
	[/sont introuvables/, 'maquettes absentes'],
	[/maquette\(s\) de menu au lieu de 2/, 'pas deux maquettes'],
	[/quasi vides/, 'maquettes vides'],
	[/les deux maquettes divergent/, 'maquettes divergentes'],
	[/l'ordre du menu ne suit pas le code/, 'ordre'],
	[/aucun libellé lisible/, 'libellés illisibles'],
	[/n'est pas dessiné/, 'bouton non dessiné'],
	[/sans être expliqué/, 'bouton non expliqué'],
];
const nature = (e) => NATURES.find(([motif]) => motif.test(e))?.[1] ?? e;

const ORDRE = ['Accueil', 'Affaires', 'Mes lots & accès', 'Annonces', 'Documents'];
const entrees = (noms) =>
	noms.map((n) => `<li class="maq-item"><span>${n.replaceAll('&', '&amp;')}</span></li>`).join('');
const BOUTON = '<span class="maq-burger"><svg></svg></span>';
const EXPLICATION = '<p class="maq-explication">Le bouton ouvre le menu.</p>';
const manuelDe = ({ bureau = ORDRE, mobile = ORDRE, bouton = BOUTON, expl = EXPLICATION } = {}) =>
	`<div class="maq-duo"><figure class="maq">${entrees(bureau)}</figure>` +
	`<figure class="maq">${bouton}${expl}${entrees(mobile)}</figure></div>\n<p class="maq-note">`;

const SAIN = {
	manuel: manuelDe(),
	routes: new Set(['/accueil', '/admin']),
	cartes: new Map([
		['/accueil', 'tous'],
		['/admin', 'admin'],
		['profil', 'tous'],
	]),
	publics: new Map([
		['/accueil', 'tous'],
		['/admin', 'admin'],
	]),
	nav: '{#each pages.filter((p) => pageAuMenu(p, $accesMenu)) as page}',
	ordre: ORDRE,
};

export function autotestManuelMenus(relever) {
	const { cas, fin } = autotest('lint:manuel-menus', (modif) =>
		relever({ ...SAIN, ...modif }).map(nature),
	);
	cas('l’état sain — `profil` cité sans route : permis', [], {});
	cas('une route du site que le manuel ne cite pas', ['menu non cité'], {
		routes: new Set(['/accueil', '/admin', '/annonces']),
		publics: new Map([...SAIN.publics, ['/annonces', 'tous']]),
	});
	cas('une page qui ne déclare pas son public', ['public non déclaré'], {
		publics: new Map([['/accueil', 'tous']]),
	});
	cas('le manuel annonce un autre public que la page', ['public divergent'], {
		cartes: new Map([...SAIN.cartes, ['/admin', 'tous']]),
	});
	cas('le manuel cite une route disparue', ['route inconnue'], {
		cartes: new Map([...SAIN.cartes, ['/ancienne', 'tous']]),
	});
	cas('le menu compare une adresse', ['rôle dans le menu'], {
		nav: `${SAIN.nav}\n{#if href === '/admin'}`,
	});
	cas('le menu écrit un rôle', ['rôle dans le menu'], {
		nav: `${SAIN.nav}\n{#if role === 'conseil_syndical'}`,
	});
	cas('le menu ne filtre plus par `pageAuMenu`', ['menu non filtré'], {
		nav: '{#each pages as page}',
	});
	cas('les maquettes retirées', ['maquettes absentes'], { manuel: '<p>Le menu</p>' });
	cas('une seule maquette', ['pas deux maquettes'], {
		manuel: `<div class="maq-duo"><figure class="maq">${entrees(ORDRE)}</figure></div>\n<p class="maq-note">`,
	});
	cas('deux maquettes quasi vides, pourtant d’accord', ['maquettes vides'], {
		manuel: manuelDe({ bureau: ['Accueil'], mobile: ['Accueil'] }),
		ordre: ['Accueil'],
	});
	cas('l’ordinateur a une entrée de plus', ['maquettes divergentes', 'ordre'], {
		manuel: manuelDe({ bureau: [...ORDRE, 'Sondages'] }),
	});
	cas('deux entrées interverties sur les deux maquettes', ['ordre', 'ordre'], {
		manuel: manuelDe({ bureau: [...ORDRE].reverse(), mobile: [...ORDRE].reverse() }),
	});
	//  Les entités se décodent en UNE passe : « &amp;nbsp; » se lit « &nbsp; », jamais
	//  une espace (CodeQL, double déséchappement) ; chaque « & » s'écrit échappé.
	const ENTITES = [
		'Accueil',
		'Prix & charges & taxes',
		'Le mot &nbsp; écrit',
		'Annonces',
		'Documents',
	];
	cas('deux « & » dans une entrée, une entité écrite en toutes lettres : lues telles quelles', [], {
		manuel: manuelDe({ bureau: ENTITES, mobile: ENTITES }),
		ordre: ENTITES,
	});
	cas('« &nbsp; » se lit comme l’espace insécable qu’il écrit', [], {
		manuel: manuelDe().replaceAll('<span>Mes lots', '<span>Mes&nbsp;lots'),
		ordre: ORDRE.map((n) => n.replace('Mes lots', 'Mes\u00a0lots')),
	});
	cas('le bouton du téléphone réduit à un caractère', ['bouton non dessiné'], {
		manuel: manuelDe({ bouton: '<span class="maq-burger">☰</span>' }),
	});
	cas('l’explication retirée, son icône restée', ['bouton non expliqué'], {
		manuel: manuelDe({ expl: '<span class="maq-explication-icone"></span>' }),
	});
	fin();
}
