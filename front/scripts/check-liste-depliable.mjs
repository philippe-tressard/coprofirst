/**
 * Auto-test de `#lib/listeDepliable.ts` — la mécanique des cartes dépliables.
 *
 * 🔴 POURQUOI (#640, 01/09/2026). Cette mécanique vivait **deux fois** dans
 * `espace-cs/+page.svelte` — une pour les membres du conseil syndical, une pour
 * ceux du syndic —, à l'identifiant près, et **rien ne l'éprouvait** : le front
 * n'a pas de lanceur de tests.
 *
 * Le décalage d'index après un retrait est la partie subtile, celle qu'on recopie
 * sans la relire. Une erreur d'un cran y ouvre la carte du voisin, ou passe en
 * édition une fiche qu'on n'a pas demandée — et cela ne se voit qu'en supprimant
 * un membre du milieu de la liste, donc jamais pendant une relecture.
 *
 * Le pattern est celui de `check-init-prestataires.mjs` : fonction PURE +
 * `--selftest`, sur le module que le site embarque, pas une copie.
 *
 * Usage : npm run lint:liste-depliable   (`--selftest` : l'épreuve, seule mesure de ce fichier)
 *
 * Le module est en TypeScript : Node le lit sans drapeau depuis 22.18 (#2293).
 */
import { REPLIE, ajouter, basculer, editer, retirer } from '../src/lib/listeDepliable.ts';
import { autotest } from './lib-autotest.mjs';

//  Ce fichier n'est QUE l'épreuve du module : hors `--selftest`, il n'a rien à mesurer,
//  et se taire vaudrait un vert (#3452). Le harnais est `lib-autotest`.
if (!process.argv.includes('--selftest')) {
	console.error('✗ lint:liste-depliable — rien à mesurer hors de `--selftest` : INCONNU.');
	process.exit(2);
}
const FONCTIONS = { basculer, editer, ajouter, retirer };
const { cas, fin } = autotest('lint:liste-depliable', (nom, ...args) => FONCTIONS[nom](...args));
const verifier = (nom, [fonction, ...args], attendu) => cas(nom, attendu, fonction, ...args);

const etat = (ouvert, edite) => ({ ouvert, edite });

// ── Déplier / replier ────────────────────────────────────────────────────────
verifier('rien d’ouvert → déplier la 2e', ['basculer', REPLIE, 2], etat(2, null));
verifier('la 2e ouverte → la replier', ['basculer', etat(2, null), 2], etat(null, null));
verifier('la 2e ouverte → ouvrir la 5e', ['basculer', etat(2, null), 5], etat(5, null));
//  🔴 Le clic ne referme PAS une carte en édition : il sert à poser le curseur
//  dans un champ, et replier effacerait la saisie sans prévenir.
verifier('la 2e en édition → le clic ne fait rien', ['basculer', etat(2, 2), 2], etat(2, 2));
//  … mais il ouvre bien une AUTRE carte, sinon la liste serait bloquée dès qu'une
//  fiche est en cours d'édition.
verifier('la 2e en édition → ouvrir la 5e', ['basculer', etat(2, 2), 5], etat(5, 2));

// ── Éditer ───────────────────────────────────────────────────────────────────
//  La fin d'édition n'a pas de fonction : l'annuaire replie la carte (`REPLIE`)
//  après l'enregistrement. `terminerEdition` (la carte restait dépliée) n'avait pour
//  appelant que ce cas, retiré avec elle le 13/12/2026 (#3457).
verifier('« Modifier » ouvre ET édite', ['editer', 3], etat(3, 3));

// ── Ajouter ──────────────────────────────────────────────────────────────────
//  La longueur passée est celle d'APRÈS l'ajout : c'est ce dont l'appelant
//  dispose. Lui demander `longueur - 1` inviterait à l'erreur d'un cran.
verifier('ajout dans une liste vide', ['ajouter', 1], etat(0, 0));
verifier('ajout en 4e position', ['ajouter', 4], etat(3, 3));

// ── Retirer : le décalage d’index ────────────────────────────────────────────
verifier('retirer la carte ouverte', ['retirer', etat(2, null), 2], etat(null, null));
verifier('retirer la carte éditée', ['retirer', etat(2, 2), 2], etat(null, null));
//  Cas 2 : une carte APRÈS celle qu'on retire — son index descend d'un cran.
verifier('retirer avant l’ouverte', ['retirer', etat(5, null), 2], etat(4, null));
verifier('retirer avant l’éditée', ['retirer', etat(5, 5), 2], etat(4, 4));
//  Cas 3 : une carte AVANT — rien ne bouge. C'est celui qu'on oublie.
verifier('retirer après l’ouverte', ['retirer', etat(1, null), 4], etat(1, null));
verifier('retirer sur une liste sans rien d’ouvert', ['retirer', REPLIE, 0], etat(null, null));
//  🔴 L'écriture dupliquée ne traitait pas ce cas : elle supposait qu'on ne peut
//  pas éditer une carte sans l'avoir ouverte. Vrai aujourd'hui — le bouton pose
//  les deux ensemble —, mais l'invariance n'était écrite nulle part, et `edite`
//  serait resté pointé sur la carte suivante.
verifier('éditée sans être ouverte, on la retire', ['retirer', etat(null, 2), 2], etat(null, null));

fin();
