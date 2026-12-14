/**
 * Le harnais des autotests (`--selftest`) des contrôles du front — **écrit une fois**.
 *
 * ## Pourquoi ce module existe (#3450, audit du 13/12/2026)
 *
 * Trente-six contrôles réécrivaient le même harnais : un drapeau d'échec, une
 * fonction `t(libellé, attendu, source)` qui compare et imprime PASS ou FAIL, puis
 * une sortie selon le drapeau. Quatre copies étaient identiques au caractère près
 * (`check-entete-carte`, `check-identite-membre`, `check-message-erreur`,
 * `check-texte`). Une copie de harnais diverge comme une autre : l'une compare par
 * `===`, l'autre par `JSON.stringify`, une troisième oublie la sortie non nulle.
 *
 * ## L'usage
 *
 * ```js
 * import { autotest } from './lib-autotest.mjs';
 * if (process.argv.includes('--selftest')) {
 *   const { cas, fin } = autotest('lint:exemple', verdict);
 *   cas('une forme saine', 'ok', '<div>…</div>');
 *   cas('une forme fautive', 'refus', '<div>…</div>');
 *   fin(); // sort : 0 si tout passe, 1 sinon — ne revient pas
 * }
 * ```
 *
 * `verdict(...args)` rend une valeur, comparée à l'attendu par égalité
 * STRUCTURELLE (JSON). `verifier(libellé, attendu, obtenu)` compare une valeur
 * déjà calculée — un second verdict dans le même autotest. Un autotest sans aucun cas échoue : il ne prouverait rien
 * (`standards/04` §2, le cas zéro).
 *
 * Les contrôles qui ont encore leur copie passent sur ce harnais au fil de l'eau,
 * famille par famille (#3450).
 */

/** Égalité structurelle : la forme JSON des deux valeurs. */
export function egaux(a, b) {
	return JSON.stringify(a) === JSON.stringify(b);
}

/**
 * Un autotest : `cas(libellé, attendu, ...args)` compare `verdict(...args)` à
 * `attendu` ; `fin()` imprime le bilan et termine le processus.
 */
export function autotest(nom, verdict) {
	let joues = 0;
	let echecs = 0;
	function cas(libelle, attendu, ...args) {
		let obtenu;
		try {
			obtenu = verdict(...args);
		} catch (e) {
			obtenu = `exception : ${e.message}`;
		}
		verifier(libelle, attendu, obtenu);
	}
	/** Une valeur déjà calculée, comparée à l'attendu : un second verdict dans le même autotest. */
	function verifier(libelle, attendu, obtenu) {
		joues += 1;
		if (egaux(obtenu, attendu)) {
			console.log(`PASS  ${libelle}`);
		} else {
			echecs += 1;
			console.error(
				`FAIL  ${libelle}\n      attendu : ${JSON.stringify(attendu)}\n      obtenu  : ${JSON.stringify(obtenu)}`,
			);
		}
	}
	function fin() {
		if (joues === 0) {
			console.error(`✗ ${nom} --selftest — aucun cas joué : l'autotest ne prouve rien.`);
			process.exit(1);
		}
		if (echecs) {
			console.error(`✗ ${nom} --selftest — ${echecs} cas sur ${joues} en échec.`);
			process.exit(1);
		}
		console.log(`✓ ${nom} --selftest — ${joues} cas.`);
		process.exit(0);
	}
	return { cas, verifier, fin };
}
