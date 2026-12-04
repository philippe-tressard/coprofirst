/**
 * Depuis QUAND le bridge est hors ligne — une durée qui survit à sa recréation (#3242).
 *
 * Pourquoi : l'horodatage vivait en mémoire, initialisé au démarrage. La bascule
 * de 02:00 recrée le conteneur chaque nuit, tout déploiement aussi ; le seul
 * lecteur qui alerte est le contrôle de 06:00 (`api/app/utils/verdict_whatsapp`,
 * seuil de 6 h). Une panne de plusieurs jours se lisait donc « hors ligne depuis
 * 4 h » chaque matin, et le verdict durable ne tombait jamais (01/12/2026 : hors
 * ligne depuis 01:14 sur rpi2, compteur reparti de 04:43 sur rpi1).
 *
 * Ce module garde l'horodatage dans un fichier de `auth_state`, le volume que la
 * bascule recopie à froid d'un nœud à l'autre (`bascule.sh`, phase 2) : la durée
 * suit le bridge quand il change de nœud.
 *
 * Trois règles, chacune pour une raison :
 * - l'état est TOUJOURS écrit, en ligne compris (`null`) : la copie de la bascule
 *   (`cp -a`) écrase un fichier, elle n'en retire aucun — une absence laisserait
 *   au pair l'horodatage d'une panne finie ;
 * - au démarrage, un état « en ligne » (ou illisible) part de l'instant présent :
 *   le bridge l'était jusqu'à son arrêt, la minute de connexion n'est pas une panne ;
 * - l'écriture est atomique (fichier temporaire puis `rename`, synchrones) : un
 *   arrêt pendant l'écriture laisse l'ancien état, jamais un fichier tronqué.
 *
 * Limite assumée : après un FAILOVER, le volume du nœud qui reprend date de sa
 * dernière bascule ; un horodatage de panne qu'il porterait encore se relit tel
 * quel jusqu'à la première connexion.
 *
 * Ne lève jamais : un fichier qu'on ne peut écrire se journalise, et la durée en
 * mémoire reste juste jusqu'au prochain redémarrage.
 */
const fs = require("fs");
const path = require("path");

//: Le nom du fichier, à côté de l'état de Baileys (qui n'en lit que les siens).
const FICHIER_HORS_LIGNE = "bridge-hors-ligne.json";

// Un horodatage ISO relu du fichier, ou `null` s'il n'en est pas un (ou s'il est
// dans le futur : une horloge qui a reculé ne fait pas une panne).
function horodatageValide(valeur, maintenant) {
  if (typeof valeur !== "string") return null;
  const t = Date.parse(valeur);
  if (Number.isNaN(t) || t > maintenant.getTime()) return null;
  return new Date(t).toISOString();
}

/**
 * @param {string} dossier  le dossier de l'état (`AUTH_DIR`)
 * @param {{maintenant?: () => Date, journal?: {warn: Function}}} [options]
 */
function creerSuiviHorsLigne(dossier, { maintenant = () => new Date(), journal = console } = {}) {
  const fichier = path.join(dossier, FICHIER_HORS_LIGNE);

  function ecrire(valeur) {
    try {
      fs.mkdirSync(dossier, { recursive: true });
      const temporaire = `${fichier}.tmp`;
      fs.writeFileSync(temporaire, JSON.stringify({ hors_ligne_depuis: valeur }));
      fs.renameSync(temporaire, fichier);
    } catch (e) {
      journal.warn({ err: e.message, fichier }, "Horodatage hors ligne non conservé");
    }
  }

  function relire() {
    try {
      return JSON.parse(fs.readFileSync(fichier, "utf8")).hors_ligne_depuis;
    } catch (_) {
      return null; // absent ou illisible : rien ne dit une panne antérieure
    }
  }

  let depuis = horodatageValide(relire(), maintenant()) ?? maintenant().toISOString();
  ecrire(depuis);

  return {
    /** L'horodatage servi par `/status` : `null` quand le bridge est en ligne. */
    depuis: () => depuis,
    /** Hors ligne : garde le DÉBUT de la panne, ne le repousse jamais. */
    marquer() {
      if (depuis !== null) return;
      depuis = maintenant().toISOString();
      ecrire(depuis);
    },
    /** En ligne : la panne est finie, et le fichier le dit. */
    effacer() {
      if (depuis === null) return;
      depuis = null;
      ecrire(null);
    },
  };
}

module.exports = { creerSuiviHorsLigne, FICHIER_HORS_LIGNE };
