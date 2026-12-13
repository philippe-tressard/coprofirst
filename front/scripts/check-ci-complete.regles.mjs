/**
 * Les contrôles du front qui n'ont pas de `--selftest`, et pourquoi — lu par
 * `check-ci-complete.mjs` (#3452, audit du 13/12/2026).
 *
 * Un contrôle prouve qu'il refuse ce qu'il doit refuser (`standards/04` §11 et
 * §46). L'audit a trouvé trois contrôles défaillants parmi ceux qui ne s'étaient
 * jamais vus refuser : `check-workflow-envoye` (deux rangées sur cinq non lues),
 * `check-ci-complete` (vert sur trois mutations du workflow), `check-gardes-auth`
 * (premier bloc `<script>` seul).
 *
 * 🔴 Les deux listes ne font que BAISSER. Un contrôle neuf a son `--selftest`, ou
 * il ne passe pas `lint:ci`. Une entrée qui ne sert plus — le fichier a disparu, ou
 * il a reçu son autotest — fait échouer : retirer la ligne.
 */

/** Ceux qui rejouent leurs cas à CHAQUE passe — vérifié le 13/12/2026, fichier par fichier. */
export const EPREUVE_A_CHAQUE_PASSE = {
	'check-cles-listes.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-detail-erreur.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-droits-recomposes.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-fermeture-modale.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-filtre-statuts.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-infobulles.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-perimetre-herite.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
	'check-prompt-origine.mjs': 'sa table `CAS` est rejouée avant chaque relevé',
};

/**
 * La dette : aucun cas fautif ni sain n'est joué. Chaque autotest écrit retire sa
 * ligne. L'ordre de traitement : ceux qui lisent une balise ou un bloc par motif,
 * puis ceux des règles de rang 1 (#3452).
 */
export const SANS_EPREUVE = [
	'check-accordeon.mjs',
	'check-apercu-branche.mjs',
	'check-api-svelte4.mjs',
	'check-audit.mjs',
	'check-balises.mjs',
	'check-cadre-geste.mjs',
	'check-charte-recomposee.mjs',
	'check-classe-relayee.mjs',
	'check-classes-nues.mjs',
	'check-client-api.mjs',
	'check-client-appele.mjs',
	'check-confirmation.mjs',
	'check-consignes.mjs',
	'check-couches.mjs',
	'check-css-orphelin.mjs',
	'check-description-unique.mjs',
	'check-diffusion-auteur.mjs',
	'check-ecrans-non-visites.mjs',
	'check-editeur-riche.mjs',
	'check-entete-page.mjs',
	'check-eslint-ignore.mjs',
	'check-etat-liste.mjs',
	'check-etats.mjs',
	'check-fichiers.mjs',
	'check-formulaire-creation.mjs',
	'check-formulaire-dans-section.mjs',
	'check-gardes-auth.mjs',
	'check-geste-edition.mjs',
	'check-html.mjs',
	'check-init-prestataires.mjs',
	'check-intitules-section.mjs',
	'check-libelle-perimetre.mjs',
	'check-libelles-associes.mjs',
	'check-libelles-soumission.mjs',
	'check-libelles-taches.mjs',
	'check-liste-depliable.mjs',
	'check-manuel-menus.mjs',
	'check-manuel-profils.mjs',
	'check-manuels.mjs',
	'check-modales.mjs',
	'check-noms.mjs',
	'check-notifications.mjs',
	'check-onglets-reserves.mjs',
	'check-options-publication.mjs',
	'check-pages-surcharge.mjs',
	'check-pages.mjs',
	'check-perimetres.mjs',
	'check-pied-formulaire.mjs',
	'check-plafond-liste.mjs',
	'check-renouvellement-session.mjs',
	'check-routes-atteignables.mjs',
	'check-seuils-affiche.mjs',
	'check-styles-nus.mjs',
	'check-teinte-perimetre.mjs',
	'check-titre-double.mjs',
];
