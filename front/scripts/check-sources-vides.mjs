/**
 * `lint:sources-vides` — un contrôle qui ne lit plus rien ne dit pas ✓ (#3449).
 *
 * Rejoué le 13/12/2026 sur une copie du front dont `src/` était VIDE, sept
 * contrôles restaient verts : `lint:dates`, `lint:droits`, `lint:etage-libelle`,
 * `lint:infobulles`, `lint:note-etoiles`, `lint:tables-statuts` et
 * `lint:imports-declares`. Aucun n'avait de plancher de fichiers lus : un
 * parcours tombé à vide — un dossier renommé, une extension changée — les
 * aurait laissés verts sans un mot (`standards/04` §2).
 *
 * Ce contrôle refait l'épreuve à chaque passe : il copie `scripts/`, relie le
 * reste du dépôt, laisse `src/` vide, et lance TOUS les `check-*.mjs` — fermé
 * par défaut : aucun tri par motif ne décide qui lit `src`. Un seul qui sort 0
 * est refusé, sauf s'il se déclare dans `EXCEPTIONS` avec sa raison, et
 * l'exception échoue dès qu'elle ne sert plus.
 *
 * Deux garde-fous de l'épreuve elle-même : un contrôle interrompu (délai,
 * signal) n'a rien refusé, il rend le tout INCONNU ; et des TÉMOINS, rejoués sur
 * le même miroir avec le vrai `src/`, doivent y sortir 0 — sans quoi le miroir
 * est cassé, et tous les rouges ne prouveraient rien.
 *
 * ⚠️ Ce qu'il ne prouve pas : beaucoup de contrôles rougissent sur un `src/`
 * vide parce qu'un fichier qu'ils nomment manque (`stores/auth.ts`), pas par un
 * plancher. Un parcours qui rétrécirait sans se vider reste l'affaire du
 * plancher de chacun (`plancherAtteint`, `controler`).
 *
 * 🔴 Le miroir RELIE le vrai dépôt (`api/`, `docs/`, `front/build`…) : un contrôle
 * n'écrit jamais pendant une passe ordinaire — sinon il écrirait ici dans le vrai
 * arbre. Les seuls qui écrivent le font sous un drapeau (`manuel-anglais --ecrire`)
 * ou dans un dossier temporaire (`evenements --selftest`).
 *
 * Lancer : node scripts/check-sources-vides.mjs [--selftest]
 */
import { spawnSync } from 'node:child_process';
import {
	cpSync,
	existsSync,
	mkdirSync,
	mkdtempSync,
	readdirSync,
	rmSync,
	symlinkSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { autotest } from './lib-autotest.mjs';

const SCRIPTS = dirname(fileURLToPath(import.meta.url));
const FRONT = join(SCRIPTS, '..');
const DEPOT = join(FRONT, '..');

/** Les contrôles qui restent verts sur un `src/` vide, et pourquoi (13/12/2026). */
const LIT_E2E = 'lit `e2e/`, jamais `src/` : son plancher porte sur les specs';
const LIT_LES_MANIFESTES = 'lit `package.json` et `package-lock.json`, jamais `src/`';
const LIT_LE_MANUEL = 'lit le manuel (`docs/`), jamais `src/`';
const LIT_LES_SCRIPTS = 'lit `scripts/`, jamais `src/`';
const EXCEPTIONS = {
	'check-ci-complete.mjs': 'lit `package.json`, `ci.yml` et `scripts/`, jamais `src/`',
	'check-cible-tactile.mjs': LIT_E2E,
	'check-defilement.mjs': LIT_E2E,
	'check-e2e-lectures.mjs': LIT_E2E,
	'check-e2e-mise-en-page.mjs': LIT_E2E,
	'check-e2e-serveur.mjs': 'lit `playwright.config.ts`, jamais `src/`',
	'check-e2e-test.mjs': LIT_E2E,
	'check-echappement-motif.mjs': LIT_LES_SCRIPTS,
	'check-eslint-ignore.mjs': 'lit `.gitignore` et `eslint.config.js`, jamais `src/`',
	'check-lecture-balises.mjs': LIT_LES_SCRIPTS,
	'check-licence-manifestes.mjs': LIT_LES_MANIFESTES,
	'check-lock-coherent.mjs': LIT_LES_MANIFESTES,
	'check-manuel-volume.mjs': LIT_LE_MANUEL,
	'check-manuels.mjs': LIT_LE_MANUEL,
	'check-parcours-maison.mjs': LIT_LES_SCRIPTS,
	'check-commentaires-maison.mjs': LIT_LES_SCRIPTS,
	'check-harnais-maison.mjs': LIT_LES_SCRIPTS,
	'check-sections-e2e.mjs': LIT_E2E,
};

/**
 * Les contrôles qui ne sont pas rejoués, et pourquoi : l'épreuve ne dépend ni du
 * réseau, ni d'un service tiers, ni d'un build présent ou non. Aucun ne lit `src/`.
 */
const LIT_LE_BUILD =
	'lit le front construit (`build/`), jamais `src/` : vert ou rouge selon qu’un build existe';
const NON_REJOUES = {
	'check-audit.mjs': 'interroge le registre npm (`npm audit`) ; lit l’arbre de dépendances',
	'check-csp-servie.mjs': LIT_LE_BUILD,
	'check-navigateurs-anciens.mjs': LIT_LE_BUILD,
	'check-sw-enregistre.mjs': LIT_LE_BUILD,
	'check-sw-url.mjs': LIT_LE_BUILD,
	'check-version-servie.mjs': LIT_LE_BUILD,
};

/** Des contrôles sains, qui DOIVENT sortir 0 sur le miroir quand `src/` est le vrai. */
const TEMOINS = ['check-note-etoiles.mjs', 'check-infobulles.mjs'];

/** Sous ce nombre de contrôles, la liste de `scripts/` ne se lit plus. */
const PLANCHER = 150;

/** Le code d'un lancement, `null` s'il n'a pas abouti (délai, signal, erreur). PURE. */
export function codeDe(r) {
	return r.error || r.signal || r.status === null ? null : r.status;
}

/**
 * Le verdict, sans entrée ni sortie. PURE. `codes` : fichier → code de sortie,
 * `null` pour un lancement qui n'a pas abouti. Rend `{ verts, mortes,
 * interrompus }`.
 */
export function verdict(codes, exceptions) {
	const fichiers = Object.keys(codes);
	return {
		verts: fichiers.filter((f) => codes[f] === 0 && !(f in exceptions)),
		mortes: Object.keys(exceptions).filter((f) => codes[f] !== 0),
		interrompus: fichiers.filter((f) => codes[f] === null),
	};
}

if (process.argv.includes('--selftest')) {
	const { cas, verifier, fin } = autotest('lint:sources-vides', verdict);
	const rien = { verts: [], mortes: [], interrompus: [] };
	cas('tous rouges : rien à dire', rien, { 'a.mjs': 1, 'b.mjs': 2 }, {});
	cas('un vert non déclaré est refusé', { ...rien, verts: ['a.mjs'] }, { 'a.mjs': 0 }, {});
	cas('un vert déclaré passe', rien, { 'a.mjs': 0 }, { 'a.mjs': 'r' });
	cas(
		'une exception devenue rouge ne sert plus',
		{ ...rien, mortes: ['a.mjs'] },
		{ 'a.mjs': 1 },
		{
			'a.mjs': 'r',
		},
	);
	cas(
		'un contrôle interrompu n’a rien refusé',
		{ ...rien, interrompus: ['a.mjs'] },
		{ 'a.mjs': null },
		{},
	);
	verifier(
		'un délai dépassé ne vaut pas un refus',
		null,
		codeDe({ status: null, signal: 'SIGTERM' }),
	);
	verifier(
		'une erreur de lancement non plus',
		null,
		codeDe({ status: null, error: new Error('x') }),
	);
	verifier('un code de sortie se lit', 1, codeDe({ status: 1, signal: null }));
	fin();
}

/** Un dépôt miroir : tout relié, sauf `front/scripts` (copié) et `front/src` (vide). */
function miroir() {
	const racine = mkdtempSync(join(tmpdir(), 'sources-vides-'));
	for (const e of readdirSync(DEPOT)) {
		if (e !== 'front' && e !== '.git') symlinkSync(join(DEPOT, e), join(racine, e));
	}
	const front = join(racine, 'front');
	mkdirSync(join(front, 'src'), { recursive: true });
	for (const e of readdirSync(FRONT)) {
		if (e === 'src' || e === 'scripts') continue;
		symlinkSync(join(FRONT, e), join(front, e));
	}
	//  Copié, jamais relié : Node résout un script relié vers son vrai chemin, et
	//  le contrôle relirait alors le vrai `src/`.
	cpSync(SCRIPTS, join(front, 'scripts'), { recursive: true });
	return { racine, front };
}

const controles = readdirSync(SCRIPTS)
	.filter((f) => /^check-.*\.mjs$/.test(f) && !/\.(regles|selftest)\.mjs$/.test(f))
	.filter((f) => f !== 'check-sources-vides.mjs' && !(f in NON_REJOUES));
const absents = Object.keys(NON_REJOUES).filter((f) => !existsSync(join(SCRIPTS, f)));
if (absents.length) {
	console.error(`✗ NON_REJOUES nomme un contrôle disparu — le retirer : ${absents.join(', ')}`);
	process.exit(1);
}
if (controles.length < PLANCHER) {
	console.error(
		`✗ lint:sources-vides : ${controles.length} contrôle(s) lus, au moins ${PLANCHER} ` +
			'attendus — `scripts/` ne se lit plus : INCONNU.',
	);
	process.exit(1);
}

const lancer = (front, f) =>
	codeDe(
		spawnSync(process.execPath, [join('scripts', f)], {
			cwd: front,
			stdio: 'ignore',
			timeout: 60_000,
		}),
	);

const { racine, front } = miroir();
const codes = {};
const temoins = {};
try {
	for (const f of controles) codes[f] = lancer(front, f);
	//  Le bras témoin : le même miroir, le vrai `src/`.
	rmSync(join(front, 'src'), { recursive: true });
	symlinkSync(join(FRONT, 'src'), join(front, 'src'));
	for (const f of TEMOINS) temoins[f] = lancer(front, f);
} finally {
	rmSync(racine, { recursive: true, force: true });
}

const temoinsKo = TEMOINS.filter((f) => temoins[f] !== 0);
if (temoinsKo.length) {
	console.error(
		`✗ lint:sources-vides : ${temoinsKo.join(', ')} ne sort pas 0 sur le miroir avec le vrai ` +
			'`src/` — le miroir est cassé, ses rouges ne prouvent rien : INCONNU.',
	);
	process.exit(1);
}
const { verts, mortes, interrompus } = verdict(codes, EXCEPTIONS);
if (interrompus.length) {
	console.error(
		`✗ lint:sources-vides : ${interrompus.join(', ')} n’a pas abouti (délai, signal) — ` +
			'un contrôle interrompu n’a rien refusé : INCONNU.',
	);
	process.exit(1);
}
if (mortes.length) {
	console.error(`✗ Exception(s) qui ne servent plus — les retirer : ${mortes.join(', ')}`);
}
if (verts.length) {
	console.error(
		`\n✗ ${verts.length} contrôle(s) restent VERTS sur un \`src/\` vide :\n\n` +
			verts.map((f) => `   scripts/${f}`).join('\n') +
			'\n\n  Un parcours tombé à vide n’est pas « aucune faute ». Lui donner un plancher' +
			'\n  de fichiers lus : `plancherAtteint` (`lib-source-unique.mjs`), ou' +
			'\n  `controler`, qui l’a pour chaque racine.\n',
	);
}
if (verts.length || mortes.length) process.exit(1);
console.log(
	`✓ lint:sources-vides — ${controles.length} contrôle(s) rejoués sur un \`src/\` vide : ` +
		`aucun ne conclut, hors ${Object.keys(EXCEPTIONS).length} déclarés ; ` +
		`${TEMOINS.length} témoins verts sur le vrai.`,
);
