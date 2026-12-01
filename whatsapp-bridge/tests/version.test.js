/**
 * La version annoncée à WhatsApp (#3230) — et ce qui la fait arriver dans l'image.
 *
 * Le 01/12/2026, WhatsApp a refusé le bridge par un 405 toute la journée : la
 * version venait du fichier de master Baileys, périmé. `version.js` préfère la
 * révision que WhatsApp Web sert ; ces tests en tiennent l'ordre, les replis et
 * la borne de durée, sources injectées — aucun appel ne quitte la machine.
 *
 * Lancé par la CI avec le reste (`npm test`, dans `whatsapp-bridge/`).
 */
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { choisirVersion, versionValide } = require("../version");

const WEB = [2, 3000, 1056670190];
const MASTER = [2, 3000, 1043857760];
const EMBARQUEE = [2, 3000, 1043857760];

const reussit = (version) => async () => ({ version, isLatest: true });
// La forme d'échec des `fetchLatest*` de Baileys : elles ne lèvent pas, elles
// rendent la version embarquée avec `isLatest: false`.
const echoue = (message) => async () => ({ version: EMBARQUEE, isLatest: false, error: new Error(message) });

test("WhatsApp Web passe avant master Baileys", async () => {
  const appels = [];
  const r = await choisirVersion([
    { nom: "WhatsApp Web", lire: async (o) => (appels.push("web"), reussit(WEB)(o)) },
    { nom: "Baileys (master)", lire: async (o) => (appels.push("master"), reussit(MASTER)(o)) },
  ]);
  assert.deepEqual(r.version, WEB);
  assert.equal(r.source, "WhatsApp Web");
  assert.deepEqual(appels, ["web"], "master n'est pas lu quand WhatsApp Web répond");
});

test("WhatsApp Web en échec : master Baileys, et l'échec est dit", async () => {
  const r = await choisirVersion([
    { nom: "WhatsApp Web", lire: echoue("sw.js illisible") },
    { nom: "Baileys (master)", lire: reussit(MASTER) },
  ]);
  assert.deepEqual(r.version, MASTER);
  assert.equal(r.source, "Baileys (master)");
  assert.match(r.echecs.join(), /WhatsApp Web : sw\.js illisible/);
});

test("toutes les sources en échec : la version embarquée, nommée comme telle", async () => {
  const r = await choisirVersion([
    { nom: "WhatsApp Web", lire: echoue("réseau") },
    { nom: "Baileys (master)", lire: echoue("réseau") },
  ]);
  assert.deepEqual(r.version, EMBARQUEE);
  assert.match(r.source, /embarquée/);
  assert.equal(r.echecs.length, 2);
});

test("une source qui lève ou rend n'importe quoi ne casse pas le choix", async () => {
  const r = await choisirVersion([
    { nom: "WhatsApp Web", lire: async () => { throw new Error("boum"); } },
    { nom: "Baileys (master)", lire: async () => ({ version: "2.3000", isLatest: true }) },
  ]);
  assert.equal(r.version, null, "rien d'utilisable : Baileys garde sa valeur par défaut");
  assert.equal(r.echecs.length, 2);
});

test("une source qui pend est abandonnée à la borne", async () => {
  const debut = Date.now();
  const r = await choisirVersion(
    [
      { nom: "WhatsApp Web", lire: () => new Promise(() => {}) },
      { nom: "Baileys (master)", lire: reussit(MASTER) },
    ],
    { delaiMs: 50 }
  );
  assert.deepEqual(r.version, MASTER);
  assert.match(r.echecs.join(), /aucune réponse en 50 ms/);
  assert.ok(Date.now() - debut < 2000);
});

test("la borne est aussi transmise à la source (délai de la requête)", async () => {
  let recu;
  await choisirVersion([{ nom: "WhatsApp Web", lire: async (o) => ((recu = o), { version: WEB, isLatest: true }) }], { delaiMs: 1234 });
  assert.equal(recu.timeout, 1234);
});

test("versionValide : un triplet d'entiers, rien d'autre", () => {
  assert.ok(versionValide(WEB));
  for (const v of [null, [2, 3000], [2, "3000", 1], [2, 3000, 1.5], [2, 3000, -1], "2.3000.1"]) {
    assert.equal(versionValide(v), false, JSON.stringify(v));
  }
});

test("index.js tire sa version de choisirVersion, WhatsApp Web en tête", () => {
  const source = fs.readFileSync(path.join(__dirname, "..", "index.js"), "utf8");
  const appel = source.match(/choisirVersion\(\[([\s\S]*?)\]\)/);
  assert.ok(appel, "index.js n'appelle plus choisirVersion");
  const web = appel[1].indexOf("fetchLatestWaWebVersion");
  const master = appel[1].indexOf("fetchLatestBaileysVersion");
  assert.ok(web >= 0 && (master < 0 || web < master), "WhatsApp Web doit être la première source");
  assert.doesNotMatch(source, /await fetchLatestBaileysVersion\(/, "la version ne se lit plus seule sur master Baileys");
});

// Les tests tournent depuis le dossier source : un module requis mais absent du
// `COPY` du Dockerfile y passerait, et l'image planterait au démarrage.
test("tout module local requis par le bridge est copié dans l'image", () => {
  const racine = path.join(__dirname, "..");
  const dockerfile = fs.readFileSync(path.join(racine, "Dockerfile"), "utf8");
  const copies = new Set(
    dockerfile
      .split("\n")
      .filter((l) => /^COPY\s/.test(l))
      .flatMap((l) => l.trim().split(/\s+/).slice(1, -1))
  );
  const vus = new Set();
  const aVoir = ["index.js"];
  while (aVoir.length) {
    const fichier = aVoir.pop();
    if (vus.has(fichier)) continue;
    vus.add(fichier);
    const texte = fs.readFileSync(path.join(racine, fichier), "utf8");
    for (const [, local] of texte.matchAll(/require\(\s*["']\.\/([^"']+)["']\s*\)/g)) {
      aVoir.push(local.endsWith(".js") ? local : `${local}.js`);
    }
  }
  const manquants = [...vus].filter((f) => !copies.has(f));
  assert.deepEqual(manquants, [], `absents du COPY du Dockerfile : ${manquants.join(", ")}`);
});
