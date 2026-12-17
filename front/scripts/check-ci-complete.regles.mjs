/**
 * Les contrôles du front dispensés de `--selftest`, et pourquoi — lu par
 * `check-ci-complete.mjs` (#3452, audit du 13/12/2026).
 *
 * Un contrôle prouve qu'il refuse ce qu'il doit refuser (`standards/04` §11 et
 * §46). L'audit a trouvé trois contrôles défaillants parmi ceux qui ne s'étaient
 * jamais vus refuser : `check-workflow-envoye` (deux rangées sur cinq non lues),
 * `check-ci-complete` (vert sur trois mutations du workflow), `check-gardes-auth`
 * (premier bloc `<script>` seul).
 *
 * 🔴 La liste ne fait que BAISSER. Un contrôle neuf a son `--selftest`, ou il ne
 * passe pas `lint:ci`. Une entrée qui ne sert plus — le fichier a disparu, ou il a
 * reçu son autotest — fait échouer : retirer la ligne.
 *
 * La dette, `SANS_EPREUVE` — les contrôles dont aucun cas fautif ni sain n'était
 * joué —, comptait 51 entrées à sa création (#3452) ; la tranche 12 l'a soldée et retirée le
 * 17/12/2026. Elle ne se recrée pas : un contrôle sans épreuve n'a plus de case où
 * se déclarer.
 */

/** Ceux qui rejouent leurs cas à CHAQUE passe — vérifié le 13/12/2026, fichier par fichier. */
export const EPREUVE_A_CHAQUE_PASSE = {
	'check-cles-listes.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-detail-erreur.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-droits-recomposes.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-fermeture-modale.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-filtre-statuts.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-infobulles.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-libelle-perimetre.mjs':
		'il EXÉCUTE le rendu du front sur un arbre fixe et lit les chaînes de ses jumeaux ' +
		'Python : un rendu faux ou un jumeau qui diverge le fait échouer (7 mutants, #3452)',
	'check-perimetre-herite.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-prompt-origine.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
};
