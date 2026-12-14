/**
 * Ce que le workflow de CI EXÉCUTE vraiment — ses lignes `run:` vivantes. PURE.
 *
 * ## Pourquoi ce module existe (#3448, audit du 13/12/2026)
 *
 * `lint:ci` cherchait le NOM d'un script dans tout le texte de `ci.yml`. Trois
 * mutations du workflow le laissaient vert, éprouvées le 13/12/2026 sur une copie :
 *
 * | Mutation | Pourquoi le nom restait trouvé |
 * |---|---|
 * | l'étape `run: npm run lint:manuels` passée en commentaire | le commentaire porte le nom |
 * | la ligne `npm run e2e` retirée | « e2e » figure dans dix commentaires |
 * | le job `build-frontend` en `if: false` | ses étapes restent écrites |
 *
 * Seule compte désormais une commande qui PART : une ligne de `run:`, hors
 * commentaire, dans une étape et un job qui s'exécutent.
 *
 * ## La forme lue — celle de `ci_extraire` (`scripts/lib/lib-ci-replay.sh`)
 *
 * Le rejeu au poste lit le même fichier, en awk, sur le même modèle d'indentation :
 * jobs à 2 espaces, clés du job à 4, étapes (`- `) à 6, clés d'étape à 8, corps
 * d'un `run: |` au-delà. Les deux lectures doivent rester d'accord : un workflow
 * qui changerait de forme casserait le rejeu (il le dit), et ce module rendrait
 * moins de commandes que le cas zéro de `lint:ci` n'en exige.
 *
 * Une étape ou un job est MORT si son `if:` vaut `false` ou `failure()` : la
 * seconde forme ne part que si une étape précédente a échoué — un contrôle qui
 * n'y tourne que là ne protège rien.
 */

const MORT = /^(?:false|failure\(\)|\$\{\{\s*(?:false|failure\(\))\s*\}\})$/;

/** Retire le commentaire shell d'une ligne : un `#` en tête ou après un blanc. */
export function sansCommentaire(ligne) {
	if (/^\s*#/.test(ligne)) return '';
	return ligne.replace(/\s#.*$/, '');
}

function indentation(ligne) {
	return ligne.match(/^ */)[0].length;
}

/**
 * Les commandes vivantes du workflow : `[{ job, ligne, commande }]`, une par ligne
 * de `run:` non commentée, dans un job et une étape qui s'exécutent.
 */
export function commandesLancees(workflow) {
	const sortie = [];
	const lignes = workflow.split('\n');
	let dansJobs = false;
	let job = null;
	let jobMort = false;
	let etape = null; // { mort, commandes: [{ligne, commande}] }
	let dansRun = false;

	const clore = () => {
		if (etape && !etape.mort && !jobMort) {
			for (const c of etape.commandes) sortie.push({ job, ...c });
		}
		etape = null;
		dansRun = false;
	};

	lignes.forEach((brute, i) => {
		const n = i + 1;
		const ind = indentation(brute);
		const txt = brute.slice(ind);
		if (!dansJobs) {
			if (/^jobs:\s*$/.test(brute)) dansJobs = true;
			return;
		}
		if (dansRun) {
			if (txt === '' || ind > 8) {
				const commande = sansCommentaire(txt).trim();
				if (commande) etape.commandes.push({ ligne: n, commande });
				return;
			}
			dansRun = false;
		}
		if (txt === '' || txt.startsWith('#')) return;
		if (ind === 0) {
			clore();
			dansJobs = false;
			return;
		}
		if (ind === 2 && /^[A-Za-z0-9_-]+:\s*$/.test(txt)) {
			clore();
			job = txt.replace(/:.*$/, '');
			jobMort = false;
			return;
		}
		if (ind === 4) {
			clore();
			const si = txt.match(/^if:\s*(.+?)\s*$/);
			if (si) jobMort = MORT.test(si[1]);
			return;
		}
		let cle = txt;
		let indCle = ind;
		if (ind === 6 && txt.startsWith('- ')) {
			clore();
			etape = { mort: false, commandes: [] };
			cle = txt.slice(2);
			indCle = 8;
		}
		if (!etape || indCle !== 8) return;
		const si = cle.match(/^if:\s*(.+?)\s*$/);
		if (si) {
			etape.mort = MORT.test(si[1]);
			return;
		}
		const run = cle.match(/^run:\s*(.*)$/);
		if (!run) return;
		const valeur = run[1].trim();
		if (/^[|>][-+]?$/.test(valeur)) {
			dansRun = true;
			return;
		}
		const commande = sansCommentaire(valeur.replace(/^(["'])(.*)\1$/, '$2')).trim();
		if (commande) etape.commandes.push({ ligne: n, commande });
	});
	clore();
	return sortie;
}
