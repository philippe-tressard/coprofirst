/**
 * Garde-fou : le rendu d'un périmètre est le MÊME des deux côtés — et il est
 * EXÉCUTÉ, pas seulement cherché du regard.
 *
 * ## Pourquoi ce contrôle existe (27/08/2026)
 *
 * La règle « un espace est qualifié par son parent » est écrite **deux fois** :
 * `front/src/lib/perimetres.ts` et `api/app/utils/perimetres.py`. Ce n'est pas un
 * oubli — les contextes de build sont `./api` et `./front`, rien de la racine
 * n'entre dans les images, et le partage d'un fichier est impossible (mémoire
 * `project_partage_front_api_impossible`). Le seul pattern viable est la copie.
 *
 * Elle s'est déjà payée : le 18/08, la règle a été corrigée côté front, et le fil
 * d'activité a continué d'afficher « Toit · Toit » parce que ses libellés sont
 * calculés côté serveur. Un test Python a été ajouté ce jour-là — mais il ne
 * pouvait vérifier le front que par **présence de mots** dans le fichier, jamais
 * par son comportement. Un contrôle qui lit du texte ne sait pas si le code marche.
 *
 * ## Ce que celui-ci fait de plus
 *
 * Il **transpile** `lib/perimetres.ts` avec esbuild (déjà installé, il vient de
 * Vite), l'importe, lui donne l'arbre EXACT du ticket signalé, et compare le rendu
 * à la chaîne attendue. Puis il vérifie que cette même chaîne est écrite dans le
 * test Python : les deux implémentations sont alors tenues par **une seule**
 * attente, et l'une ne peut plus se corriger sans l'autre.
 *
 * Le contrôle s'auto-contrôle : source absente, test Python absent, transpilation
 * impossible → il ÉCHOUE, il ne conclut pas au vert (`standards/04` §2, cas zéro).
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { chargerEnsemble } from './lib/charger-module.mjs';
import { dirname, resolve } from 'node:path';

const ICI = dirname(fileURLToPath(import.meta.url));
//  ⚠️ `#lib/perimetres` est un PAQUET depuis le 10/09/2026 (le fichier unique
//  avait franchi les 500 lignes). Le chemin ci-dessous pointe le module qui
//  porte réellement ce que ce contrôle mesure — l'`index.ts` ne fait que
//  réexporter, et transpiler une réexportation ne donne rien à lire.
const SOURCE = resolve(ICI, '..', 'src', 'lib', 'perimetres', 'index.ts');
//  La langue appliquée : le repli d'un nœud supprimé la suit (#3528).
const I18N = resolve(ICI, '..', 'src', 'lib', 'i18n', 'index.ts');
const TEST_PYTHON = resolve(ICI, '..', '..', 'api', 'tests', 'test_perimetre_label_batiment.py');
//  Le jumeau du repli dans la langue (#3528) : les mêmes chaînes, côté serveur.
const TEST_REPLI = resolve(ICI, '..', '..', 'api', 'tests', 'test_perimetre_repli_langue.py');
const [REPLI_FR, REPLI_EN] = ['Bât. 99', 'Block 99'];
//  Le libellé d'un espace de niveau 3, le même au front et au serveur (#3452).
const NIVEAU_3 = 'Bât. 4 › Logement › Terrasses Balcons';

function echouer(message) {
	console.error(`✗ ${message}`);
	process.exit(1);
}

//  ── Auto-contrôle (cas zéro) ────────────────────────────────────────────────
for (const [chemin, quoi] of [
	[SOURCE, 'le rendu du front'],
	[TEST_PYTHON, 'le test jumeau côté API'],
	[TEST_REPLI, 'le test jumeau du repli côté API'],
]) {
	if (!existsSync(chemin)) {
		echouer(`Cas zéro : ${quoi} est introuvable (${chemin}) — contrôle inopérant.`);
	}
}

//  ── Le front, EXÉCUTÉ ───────────────────────────────────────────────────────
//  Un seul chargement : la langue activée est celle que `perimetreLabelUn` lit.
const { perimetres: module, i18n } = await chargerEnsemble(
	{ perimetres: SOURCE, i18n: I18N },
	echouer,
);

const { definirPerimetres, perimetreLabelUn } = module;
if (typeof i18n.activerLangue !== 'function' || typeof i18n.chargerCatalogue !== 'function') {
	echouer(
		"Cas zéro : #lib/i18n n'exporte plus activerLangue/chargerCatalogue — contrôle à revoir.",
	);
}
if (typeof definirPerimetres !== 'function' || typeof perimetreLabelUn !== 'function') {
	echouer(
		"Cas zéro : lib/perimetres.ts n'exporte plus definirPerimetres/perimetreLabelUn — " +
			'le rendu a changé de forme, mettre ce contrôle à jour.',
	);
}

/** L'arbre du ticket signalé — mêmes nœuds et mêmes `ordre` que la fixture Python. */
const noeud = (code, parent, libelle, libelle_court, ordre, extra = {}) => ({
	id: 0,
	code,
	parent,
	libelle,
	libelle_court,
	description: '',
	icone: null,
	batiment_id: null,
	profondeur: 0,
	ordre,
	actif: true,
	portee_globale: false,
	concerne_tous: false,
	selectionnable: true,
	utilise: false,
	...extra,
});

definirPerimetres([
	noeud('racine', null, 'Copropriété entière', 'Copropriété', 0, { portee_globale: true }),
	//  Un REGROUPEMENT : il ne doit jamais préfixer ses enfants.
	noeud('groupe', null, 'Bâtiments', 'Bâtiments', 10, { selectionnable: false }),
	noeud('bat', 'groupe', 'Bâtiment 4', 'Bât. 4', 3, { batiment_id: 4 }),
	noeud('bat/logement', 'bat', 'Logement', 'Logement', 1),
	noeud('bat/jardin', 'bat', 'Jardin Bâtiment', 'Jardin Bât.', 7),
	noeud('bat/logement/terrasses', 'bat/logement', 'Terrasses Balcons', 'Terrasses', 0),
	noeud('aful', null, 'AFUL', 'AFUL', 40, { portee_globale: true }),
	noeud('aful/voie', 'aful', "Voie d'accès", "Voie d'accès", 0),
]);

const echecs = [];
const verifier = (quoi, obtenu, attendu) => {
	if (obtenu !== attendu)
		echecs.push(`${quoi}\n        attendu : ${attendu}\n        obtenu  : ${obtenu}`);
};

//  1. Un espace transverse est qualifié par son parent — le défaut signalé.
verifier("un espace de l'AFUL", perimetreLabelUn('aful/voie'), "AFUL › Voie d'accès");
//  2. Un regroupement ne se dit pas : la borne de l'élargissement.
verifier('un bâtiment entier', perimetreLabelUn('bat'), 'Bâtiment 4');
//  2 bis. Un espace de niveau 3 : son parent est lui-même qualifié, au libellé COURT
//  (« Bât. 4 », pas « Bâtiment 4 »), et le regroupement n'y entre pas. L'arbre ci-dessus
//  ne le mesurait pas : « AFUL » a le même libellé long et court, et un préfixe au
//  libellé long passait (#3452). Le jumeau Python tient la même chaîne.
verifier('un espace de niveau 3', perimetreLabelUn('bat/logement/terrasses'), NIVEAU_3);
if (!readFileSync(TEST_PYTHON, 'utf8').includes(`"${NIVEAU_3}"`))
	echecs.push(`le test jumeau n'attend plus « ${NIVEAU_3} » (${TEST_PYTHON})`);
//  3. Un nœud supprimé : le repli, identique au serveur, dans la langue appliquée
//  (`test_perimetre_repli_langue.py` tient les mêmes chaînes) — et le libellé d'un
//  nœud, une donnée, reste tel qu'écrit en anglais.
verifier('un bâtiment sans nœud, en français', perimetreLabelUn('bat:99'), REPLI_FR);
i18n.activerLangue('en', await i18n.chargerCatalogue('en'));
verifier('un bâtiment sans nœud, en anglais', perimetreLabelUn('bat:99'), REPLI_EN);
verifier('un nœud, en anglais', perimetreLabelUn('aful/voie'), "AFUL › Voie d'accès");
i18n.activerLangue('fr', null);
const jumeau = readFileSync(TEST_REPLI, 'utf8');
for (const chaine of [REPLI_FR, REPLI_EN]) {
	if (!jumeau.includes(`"${chaine}"`))
		echecs.push(`le test jumeau du repli n'attend plus « ${chaine} » (${TEST_REPLI})`);
}
//  4. Le rendu d'une SÉLECTION (tri, regroupement, ordre des clics, code inconnu)
//  n'est plus calculé par le front depuis #2633 : il est servi
//  (`perimetre_label`), et `test_perimetre_label_batiment.py` tient ses cas —
//  le ticket signalé, le niveau 3, les permutations, le code inconnu.

if (echecs.length > 0) {
	console.error('✗ Le rendu des périmètres côté front ne correspond plus :');
	for (const e of echecs) console.error(`    ${e}`);
	process.exit(1);
}

console.log(
	'✓ Périmètres : le libellé d’un nœud, exécuté — qualifié par son parent, sans regroupement ; le repli d’un nœud supprimé dans la langue.',
);
