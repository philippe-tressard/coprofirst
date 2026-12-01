/**
 * La version de WhatsApp Web que le bridge annonce — la décision, sans réseau
 * (#3230).
 *
 * Pourquoi : WhatsApp refuse un client qui annonce une révision trop ancienne,
 * en fermant la connexion par un **405** avant même l'authentification. Le
 * 01/12/2026, le bridge a bouclé ainsi toute la journée : il annonçait la
 * version de `fetchLatestBaileysVersion()`, qui lit un fichier de la branche
 * master de Baileys — resté à la révision 1043857760, celle-là même qui est
 * embarquée dans le paquet —, quand WhatsApp Web servait la 1056670190. Une
 * épreuve sur un socket neuf l'a établi : 405 avec la première, QR proposé avec
 * la seconde. Monter Baileys n'y aurait rien changé.
 *
 * D'où l'ordre : la révision que WhatsApp Web sert lui-même
 * (`fetchLatestWaWebVersion`, lue dans `sw.js`), puis le fichier de master
 * Baileys, puis la version embarquée. Une source qui échoue n'est pas muette :
 * l'appelant journalise la source retenue (`index.js`), et un repli sur la
 * version embarquée se lit comme tel.
 *
 * Chaque appel est BORNÉ : une lecture qui pendrait laisserait le bridge en
 * « connecting », état que le watchdog ne relance pas.
 *
 * Ce module ne touche pas au réseau : les sources lui sont INJECTÉES
 * (`tests/version.test.js`).
 */

const DELAI_SOURCE_MS = 10_000;

/** Une version WhatsApp est un triplet d'entiers positifs, `[2, 3000, n]`. */
function versionValide(v) {
  return Array.isArray(v) && v.length === 3 && v.every((n) => Number.isInteger(n) && n >= 0);
}

function borner(promesse, delaiMs) {
  let minuteur;
  const delai = new Promise((_, refuser) => {
    minuteur = setTimeout(() => refuser(new Error(`aucune réponse en ${delaiMs} ms`)), delaiMs);
  });
  return Promise.race([promesse, delai]).finally(() => clearTimeout(minuteur));
}

/**
 * Choisit la version à annoncer.
 *
 * @param {Array<{nom: string, lire: (options: object) => Promise<{version: number[], isLatest?: boolean, error?: Error}>}>} sources
 *   dans l'ordre de préférence ; chaque `lire` a la forme des fonctions
 *   `fetchLatest*` de Baileys (en échec, elles rendent la version embarquée et
 *   `isLatest: false` au lieu de lever).
 * @param {{delaiMs?: number}} [options]
 * @returns {Promise<{version: number[] | null, source: string, echecs: string[]}>}
 *   `version` nulle si aucune source n'a rien rendu d'utilisable : l'appelant
 *   laisse alors Baileys prendre sa valeur par défaut.
 */
async function choisirVersion(sources, { delaiMs = DELAI_SOURCE_MS } = {}) {
  const echecs = [];
  let embarquee = null;
  for (const { nom, lire } of sources) {
    try {
      const r = await borner(Promise.resolve().then(() => lire({ timeout: delaiMs })), delaiMs);
      if (r && r.isLatest !== false && versionValide(r.version)) {
        return { version: r.version, source: nom, echecs };
      }
      if (r && versionValide(r.version)) embarquee = embarquee || r.version;
      echecs.push(`${nom} : ${(r && r.error && r.error.message) || "réponse inutilisable"}`);
    } catch (err) {
      echecs.push(`${nom} : ${err.message}`);
    }
  }
  return { version: embarquee, source: "version embarquée dans Baileys", echecs };
}

module.exports = { choisirVersion, versionValide, DELAI_SOURCE_MS };
