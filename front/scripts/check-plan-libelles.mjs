/**
 * Auto-test de `#lib/plan/trace.ts` — où se pose le nom d'une zone du plan des lots.
 *
 * 🔴 POURQUOI (#3979, 23/12/2026). L'API place le nom des zones enregistrées
 * (`utils/plan/aires.point_interieur`) ; l'éditeur place celui d'une forme en cours de
 * dessin, que l'API n'a pas encore vue. Les deux règles avaient le même défaut — un numéro
 * posé contre un mur — et chacune sa variante : le nom sautait à l'enregistrement.
 *
 * La table des cas est celle que `api/tests/test_plan_geometrie.py` exécute contre l'API :
 * changer une des deux règles sans l'autre fait échouer l'un des deux.
 *
 * Usage : npm run lint:plan-libelles   (`--selftest` : l'épreuve, seule mesure de ce fichier)
 */
import { readFileSync } from 'node:fs';
import { interieurDe, tailleLibelle } from '../src/lib/plan/trace.ts';
import { autotest } from './lib-autotest.mjs';

if (!process.argv.includes('--selftest')) {
	console.error('✗ lint:plan-libelles — rien à mesurer hors de `--selftest` : INCONNU.');
	process.exit(2);
}
const TABLE = new URL('../../api/tests/donnees/plan_libelles.json', import.meta.url);
const { cas: table } = JSON.parse(readFileSync(TABLE, 'utf8'));
const { cas, fin } = autotest('lint:plan-libelles', ({ points, texte, centre }) => {
	const place = interieurDe(points, texte);
	return {
		aSaPlace: Math.hypot(place[0] - centre[0], place[1] - centre[1]) < 0.02,
		debout: tailleLibelle(points, texte, place, 99).debout,
	};
});
for (const c of table) cas(c.nom, { aSaPlace: true, debout: c.debout }, c);
fin();
