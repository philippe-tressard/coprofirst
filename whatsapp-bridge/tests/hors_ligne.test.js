/**
 * La durée hors ligne survit à la recréation du bridge (#3242) — `hors_ligne.js`.
 *
 * Le cas du ticket : bridge recréé il y a 1 h, hors ligne depuis 30 h ; avant, le
 * compteur repartait au démarrage et le contrôle de 06:00 lisait « 1 h ».
 *
 * Lancé par la CI avec le reste (`npm test`, dans `whatsapp-bridge/`).
 */
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { creerSuiviHorsLigne, FICHIER_HORS_LIGNE } = require("../hors_ligne");

const H = 3600 * 1000;
const muet = { warn: () => {} };

function dossierNeuf() {
  return fs.mkdtempSync(path.join(os.tmpdir(), "hors-ligne-"));
}

function horloge(iso) {
  let t = Date.parse(iso);
  return { maintenant: () => new Date(t), avancer: (ms) => (t += ms) };
}

const relu = (dossier) =>
  JSON.parse(fs.readFileSync(path.join(dossier, FICHIER_HORS_LIGNE), "utf8")).hors_ligne_depuis;

test("le cas du ticket : recréé il y a 1 h, hors ligne depuis 30 h — la panne garde son début", () => {
  const dossier = dossierNeuf();
  const h = horloge("2026-11-30T00:00:00.000Z");
  const avant = creerSuiviHorsLigne(dossier, { ...h, journal: muet });
  avant.effacer(); // connecté
  h.avancer(1 * H);
  avant.marquer(); // la panne commence : 01:00
  h.avancer(29 * H); // la bascule de 02:00 et un déploiement recréent le conteneur

  const apres = creerSuiviHorsLigne(dossier, { ...h, journal: muet });
  apres.marquer(); // `startBaileysInner` : hors ligne, ne repousse pas le début
  h.avancer(1 * H);

  assert.equal(apres.depuis(), "2026-11-30T01:00:00.000Z");
  const heures = (h.maintenant() - Date.parse(apres.depuis())) / H;
  assert.equal(heures, 30, "le contrôle de 06:00 lit la durée réelle, au-delà du seuil de 6 h");
});

test("un bridge arrêté EN LIGNE repart de son démarrage : la minute de connexion n'est pas une panne", () => {
  const dossier = dossierNeuf();
  const h = horloge("2026-11-30T00:00:00.000Z");
  creerSuiviHorsLigne(dossier, { ...h, journal: muet }).effacer();
  assert.equal(relu(dossier), null, "l'état en ligne est ÉCRIT, pas laissé à une absence");
  h.avancer(24 * H);

  const apres = creerSuiviHorsLigne(dossier, { ...h, journal: muet });

  assert.equal(apres.depuis(), "2026-12-01T00:00:00.000Z");
  apres.effacer();
  assert.equal(apres.depuis(), null);
  assert.equal(relu(dossier), null);
});

test("marquer ne repousse jamais le début, effacer le remet à zéro", () => {
  const dossier = dossierNeuf();
  const h = horloge("2026-11-30T00:00:00.000Z");
  const suivi = creerSuiviHorsLigne(dossier, { ...h, journal: muet });
  h.avancer(H);
  suivi.marquer();
  assert.equal(suivi.depuis(), "2026-11-30T00:00:00.000Z");
  suivi.effacer();
  h.avancer(H);
  suivi.marquer();
  assert.equal(suivi.depuis(), "2026-11-30T02:00:00.000Z");
  assert.equal(relu(dossier), "2026-11-30T02:00:00.000Z");
});

test("un fichier illisible, absent ou daté du futur ne fait pas une panne", () => {
  const h = horloge("2026-11-30T00:00:00.000Z");
  for (const contenu of ["pas du json", '{"hors_ligne_depuis":"n importe quoi"}', '{"hors_ligne_depuis":"2027-01-01T00:00:00Z"}', "{}"]) {
    const dossier = dossierNeuf();
    fs.writeFileSync(path.join(dossier, FICHIER_HORS_LIGNE), contenu);
    assert.equal(creerSuiviHorsLigne(dossier, { ...h, journal: muet }).depuis(), "2026-11-30T00:00:00.000Z", contenu);
  }
  assert.equal(creerSuiviHorsLigne(dossierNeuf(), { ...h, journal: muet }).depuis(), "2026-11-30T00:00:00.000Z");
});

test("un dossier qu'on ne peut écrire se journalise, sans lever, et la mémoire reste juste", () => {
  const h = horloge("2026-11-30T00:00:00.000Z");
  const fichier = path.join(dossierNeuf(), "un-fichier");
  fs.writeFileSync(fichier, "x"); // un FICHIER là où le dossier est attendu
  const avertis = [];
  const suivi = creerSuiviHorsLigne(fichier, { ...h, journal: { warn: (...a) => avertis.push(a) } });
  suivi.effacer();
  assert.equal(suivi.depuis(), null);
  assert.ok(avertis.length >= 1, "l'échec d'écriture se dit");
});
