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
 * reste du dépôt, laisse `src/` vide, et lance chaque `check-*.mjs` qui lit
 * `src` (`litLesSources`). Un seul qui sort 0 est refusé — sauf s'il se déclare
 * dans `EXCEPTIONS`, avec sa raison, et l'exception échoue dès qu'elle ne sert
 * plus.
 *
 * Lancer : node scripts/check-sources-vides.mjs [--selftest]
 */
import { spawnSync } from 'node:child_process';
import {
	cpSync,
	mkdirSync,
	mkdtempSync,
	readdirSync,
	readFileSync,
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

/** Les contrôles qui restent verts sur un `src/` vide, et pourquoi. Aucun aujourd'hui. */
const EXCEPTIONS = {};

/** Sous ce nombre de contrôles lancés, le tri `litLesSources` a cessé de voir. */
const PLANCHER = 100;

/** Le contrôle lit-il `src/` ? Un chemin `'src'`, `'../src'` ou `…/src/…` dans son texte. PURE. */
export function litLesSources(source) {
	return /['"`/]src['"`/]|'\.\.\/src'|join\([^)]*'src'/.test(source);
}

/**
 * Le verdict, sans entrée ni sortie. PURE. `codes` : fichier → code de sortie.
 * Rend `{ verts, mortes }` : les contrôles verts non déclarés, les exceptions
 * qui ne servent plus.
 */
export function verdict(codes, exceptions) {
	const verts = Object.keys(codes).filter((f) => codes[f] === 0);
	return {
		verts: verts.filter((f) => !(f in exceptions)),
		mortes: Object.keys(exceptions).filter((f) => codes[f] !== 0),
	};
}

if (process.argv.includes('--selftest')) {
	const { cas, fin } = autotest('lint:sources-vides', (quoi, ...args) =>
		quoi === 'lit' ? litLesSources(args[0]) : verdict(...args),
	);
	cas('un contrôle qui joint `src` lit les sources', true, 'lit', "join(RACINE, 'src')");
	cas('un chemin relatif aussi', true, 'lit', "new URL('../src', import.meta.url)");
	cas('un contrôle du manuel ne les lit pas', false, 'lit', "join(DEPOT, 'docs')");
	cas('tous rouges : rien à dire', { verts: [], mortes: [] }, 'v', { 'a.mjs': 1, 'b.mjs': 2 }, {});
	cas('un vert non déclaré est refusé', { verts: ['a.mjs'], mortes: [] }, 'v', { 'a.mjs': 0 }, {});
	cas('un vert déclaré passe', { verts: [], mortes: [] }, 'v', { 'a.mjs': 0 }, { 'a.mjs': 'r' });
	cas(
		'une exception devenue rouge ne sert plus',
		{ verts: [], mortes: ['a.mjs'] },
		'v',
		{ 'a.mjs': 1 },
		{ 'a.mjs': 'r' },
	);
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
	.filter((f) => f !== 'check-sources-vides.mjs')
	.filter((f) => litLesSources(readFileSync(join(SCRIPTS, f), 'utf8')));
if (controles.length < PLANCHER) {
	console.error(
		`✗ lint:sources-vides : ${controles.length} contrôle(s) lisent \`src\`, au moins ${PLANCHER} ` +
			'attendus — le tri ne les voit plus : INCONNU.',
	);
	process.exit(1);
}

const { racine, front } = miroir();
const codes = {};
try {
	for (const f of controles) {
		const r = spawnSync(process.execPath, [join('scripts', f)], {
			cwd: front,
			stdio: 'ignore',
			timeout: 60_000,
		});
		//  Interrompu, il n'a rien conclu : ce n'est pas un vert.
		codes[f] = r.status ?? -1;
	}
} finally {
	rmSync(racine, { recursive: true, force: true });
}

const { verts, mortes } = verdict(codes, EXCEPTIONS);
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
	`✓ lint:sources-vides — ${controles.length} contrôle(s) lisent \`src\` : tous refusent de ` +
		'conclure sur un `src/` vide.',
);
