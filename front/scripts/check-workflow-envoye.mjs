/**
 * Garde-fou — **un champ de Workflow qu'on voit et qui ne part pas**.
 *
 * ## Le défaut (#435, trouvé le 17/08/2026, corrigé le 19)
 *
 * `FormulaireTicket` affichait la rangée de pastilles Workflow **en création** :
 * elles se rendaient, se cliquaient, changeaient d'aspect. Et la charge utile du
 * `POST` ne portait pas `statut` — le ticket repartait toujours en « Ouvert ».
 *
 * Le serveur, lui, l'acceptait depuis le 16/08, avec une liste blanche dérivée de
 * l'énumération et réservée au CS. **Rien n'était cassé côté serveur : c'est le
 * front qui ne demandait pas.** Un champ qu'on voit et qui ne fait rien est la
 * même faute que le `200` qui n'écrit rien, dans l'autre sens — il fabrique une
 * confiance qu'il devrait retirer.
 *
 * Le défaut est devenu visible quand le cadre #430 a proposé la section Workflow
 * aux quatre rendus : la même section **fonctionne** sur les publications
 * (`statut` part bien dans le `POST`) et ne faisait rien sur les tickets. Deux
 * entités divergentes sur un champ que le cadre déclare identique.
 *
 * ## Ce que ce contrôle vérifie
 *
 * Dans tout `Formulaire*.svelte` : si `<WorkflowPastilles valeur={X}>` est rendu
 * **modifiable** (pas de `lecture` inconditionnel), alors le nom `X` doit
 * apparaître dans la charge utile construite par le fichier.
 *
 * C'est volontairement une vérification de **présence du nom**, pas une analyse
 * de flot : un contrôle large sur du JavaScript produit des faux positifs, et un
 * contrôle qu'on apprend à ignorer ne garde plus rien (`standards/04`). Il ne
 * prouve pas que la valeur arrive au serveur — il prouve que le formulaire ne
 * l'a pas simplement **oubliée**, ce qui est exactement ce qui s'est produit.
 *
 * ⚠️ La lecture d'un champ (`valeur={objet.statut}` sur une carte d'affichage)
 * n'est pas concernée : le contrôle n'examine que les fichiers qui rendent la
 * rangée **modifiable**, et une carte d'affichage la rend en `lecture`.
 *
 * ## 🔴 La portée ne dépend PLUS du NOM du fichier (05/09/2026)
 *
 * Elle valait `Formulaire*.svelte`. Le jour où les sections 2 et 3 du ticket ont
 * été extraites dans `SectionsSpecifiquesTicket.svelte` — un découpage exigé par
 * le contrôle de modularité —, la rangée du ticket est sortie du champ du
 * contrôle : le relevé est tombé de 3 à 2, et seul le **cas zéro** l'a signalé.
 *
 * C'est le défaut décrit dans `standards/04` §35 : un contrôle qui reconnaît son
 * objet à un indice de forme (ici, un préfixe de nom) devient d'autant plus
 * aveugle que le code est bien découpé. La portée est donc désormais « tout
 * fichier qui rend `WorkflowPastilles` » — le FAIT, pas la convention.
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { balisesOuvrantes } from './lib-balises.mjs';

const RACINE = new URL('../src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');

/** Nombre minimal de rangées de workflow attendues — cas zéro.
 *
 *  🔴 Cinq depuis le 13/12/2026 (#3445). Le plancher valait trois et le relevé
 *  aussi : depuis que la traduction enveloppe les options d'une rangée
 *  (`options={X.map((o) => …)}`, #3300), l'ancienne lecture `[^>]*>` s'arrêtait
 *  au `>` de `=>` et perdait la `valeur=` de deux rangées sur cinq — sans que le
 *  plancher, atteint pile, ne dise rien. */
const RANGEES_MINIMALES = 5;

/**
 * Les balises `<WorkflowPastilles>` et `<SectionWorkflow>` d'une source, lues
 * ENTIÈRES par `lib-balises` — une expression `=>` ou `>` dans un attribut ne
 * coupe plus la balise (`standards/04` §48, #3445). PURE.
 *
 * Rend `[{ balise, index, fin }]`, triées dans l'ordre de la source.
 */
export function rangeesDe(source) {
	return [
		...balisesOuvrantes(source, 'WorkflowPastilles'),
		...balisesOuvrantes(source, 'SectionWorkflow'),
	].sort((a, b) => a.index - b.index);
}

/** La `valeur={…}` d'une balise, ou `null` — accolades imbriquées comprises. PURE. */
export function valeurDe(balise) {
	const debut = /\bvaleur=\{/.exec(balise);
	if (!debut) return null;
	let profondeur = 1;
	let i = debut.index + debut[0].length;
	const depart = i;
	for (; i < balise.length && profondeur > 0; i++) {
		if (balise[i] === '{') profondeur++;
		else if (balise[i] === '}') profondeur--;
	}
	return profondeur === 0 ? balise.slice(depart, i - 1) : null;
}

function selftest() {
	let echecs = 0;
	const verifier = (nom, obtenu, attendu) => {
		const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
		echecs += ok ? 0 : 1;
		console.log(`${ok ? 'PASS' : 'ÉCHEC'}  ${nom} → ${JSON.stringify(obtenu)}`);
	};
	const valeurs = (src) => rangeesDe(src).map((r) => valeurDe(r.balise));
	verifier('balise nue', valeurs('<WorkflowPastilles options={L} valeur={statut} />'), ['statut']);
	//  Le cas de #3445 : la liste enveloppée par la traduction AVANT `valeur=`.
	verifier(
		'options enveloppées par la traduction avant valeur=',
		valeurs(
			'<WorkflowPastilles\n\toptions={L.map((o) => ({ ...o, label: $t(o.label) }))}\n\tvaleur={x.statut}\n/>',
		),
		['x.statut'],
	);
	verifier(
		'comparaison dans un attribut',
		valeurs('<SectionWorkflow lecture={n > 0} valeur={form.statut}>…</SectionWorkflow>'),
		['form.statut'],
	);
	verifier(
		'deux balises, ordre de la source',
		valeurs('<SectionWorkflow valeur={a}></SectionWorkflow><WorkflowPastilles valeur={b} />'),
		['a', 'b'],
	);
	verifier('sans valeur= → null', valeurs('<WorkflowPastilles {valeur} />'), [null]);
	verifier(
		'fermante et mention en prose ignorées',
		rangeesDe('</SectionWorkflow> `SectionWorkflow`').length,
		0,
	);
	console.log(echecs ? `== ${echecs} ÉCHEC(S) ==` : '== TOUS OK ==');
	return echecs ? 1 : 0;
}

if (process.argv.includes('--selftest')) process.exit(selftest());

function fichiersSvelte(dir) {
	const sortie = [];
	for (const nom of readdirSync(dir)) {
		const chemin = join(dir, nom);
		if (statSync(chemin).isDirectory()) sortie.push(...fichiersSvelte(chemin));
		else if (nom.endsWith('.svelte')) sortie.push(chemin);
	}
	return sortie;
}

//  Tout fichier qui REND la rangée, quel que soit son nom (voir l'en-tête).
//  🔴 `SectionWorkflow` compte aussi (#1329) : l'affaire et l'annonce rendent
//  leur Suivi par elle depuis le 25/09/2026, et le relevé tombait à deux rangées.
const fichiers = fichiersSvelte(RACINE).filter((f) =>
	/<(WorkflowPastilles|SectionWorkflow)\b/.test(readFileSync(f, 'utf8')),
);
if (fichiers.length === 0) {
	console.error('✗ Cas zéro : aucun fichier ne rend <WorkflowPastilles> — portée cassée.');
	console.error('Ne pas lire ceci comme un succès.');
	process.exit(1);
}

const erreurs = [];
let rangees = 0;
let lues = 0;

for (const chemin of fichiers) {
	const relatif = relative(RACINE, chemin).replace(/\\/g, '/');
	const source = readFileSync(chemin, 'utf8');

	//  🔴 Les balises sont collectées d'ABORD, en une passe, entières (#3445).
	const balises = rangeesDe(source);
	lues += balises.length;
	//  Le rendu retiré de la source avant de chercher la charge utile : sinon il
	//  se répondrait à lui-même. Par les bornes lues, pas par un motif `[^>]*`.
	let sansBalises = source;
	for (const b of [...balises].reverse()) {
		sansBalises = sansBalises.slice(0, b.index) + sansBalises.slice(b.fin + 1);
	}
	for (const m of balises) {
		const attributs = m.balise;
		const valeur = valeurDe(attributs);
		if (valeur === null) continue;
		rangees++;

		//  `lecture` sans expression = toujours en lecture : rien à envoyer.
		if (/\blecture(?!=)/.test(attributs)) continue;
		if (/\blecture=\{true\}/.test(attributs)) continue;

		//  Le nom de la variable liée, sans son chemin (`form.statut_kanban` → le
		//  nom complet sert de sonde, `statut` → `statut`).
		const expr = valeur
			.trim()
			.replace(/\s*\?\?.*$/, '')
			.trim();
		const nom = expr.split('.').pop().trim();
		if (!/^[A-Za-z_$][\w$]*$/.test(nom)) continue;

		const ligne = source.slice(0, m.index).split('\n').length;

		//  Apparaît-il ailleurs que dans son propre rendu et sa déclaration ?
		//  Une charge utile l'écrit soit en abrégé (`statut,`), soit nommément
		//  (`statut: x`, `payload.statut = x`, `statut_kanban: …`).
		const dansCharge = new RegExp(`(^|[^\\w$.])${nom}\\s*[,:]|\\.${nom}\\s*=|\\b${nom}:\\s`, 'm');
		//  On retire la balise elle-même et la déclaration `let nom = …` avant de
		//  chercher : sinon le rendu se répondrait à lui-même.
		const sansRendu = sansBalises
			.replace(new RegExp(`\\blet\\s+${nom}\\b[^;\\n]*`, 'g'), '')
			.replace(new RegExp(`\\bexport\\s+let\\s+${nom}\\b[^;\\n]*`, 'g'), '');

		if (dansCharge.test(sansRendu)) continue;

		//  🔴 UN COMPOSANT DE SECTIONS NE CONSTRUIT PAS DE CHARGE UTILE — il
		//  REMONTE la valeur au formulaire par une prop liée (05/09/2026).
		//
		//  `SectionsSpecifiquesTicket` a été extrait de `FormulaireTicket` pour
		//  satisfaire le contrôle de modularité : la rangée du ticket est partie
		//  avec, la charge utile est restée. Refuser ici reviendrait à interdire
		//  la découpe ; l'accepter sans rien vérifier reviendrait à désarmer le
		//  contrôle. On suit donc la valeur d'un cran : le fichier l'exporte, et
		//  c'est chez celui qui la LIE que la charge utile doit la porter.
		//
		//  Le fait vérifié est le même — « ce que la rangée modifie finit dans un
		//  envoi » — sur une chaîne d'un maillon de plus.
		const exporte = new RegExp(String.raw`\bexport\s+let\s+${nom}\b`).test(source);
		if (exporte) {
			const composant = relatif
				.split('/')
				.pop()
				.replace(/\.svelte$/, '');
			const lieurs = fichiersSvelte(RACINE).filter((f) => {
				const src = readFileSync(f, 'utf8');
				return src.includes(`<${composant}`) && new RegExp(String.raw`\bbind:${nom}\b`).test(src);
			});
			if (lieurs.some((f) => dansCharge.test(readFileSync(f, 'utf8')))) continue;
			erreurs.push(
				`${relatif}:${ligne} — la rangée Workflow modifie « ${nom} », que ce composant ` +
					`EXPORTE : aucun des ${lieurs.length} fichier(s) qui le lient ne met ce nom dans ` +
					'une charge utile. La valeur remonte et personne ne l’envoie.',
			);
			continue;
		}

		erreurs.push(
			`${relatif}:${ligne} — la rangée Workflow modifie « ${nom} », et ce nom ` +
				"n'apparaît dans AUCUNE charge utile du fichier : les pastilles se cliquent " +
				'et le serveur ne reçoit rien.',
		);
	}
}

if (rangees < RANGEES_MINIMALES) {
	console.error(
		`✗ Cas zéro : ${rangees} rangée(s) Workflow reconnue(s) sur ${lues} balise(s) lue(s), ` +
			`${RANGEES_MINIMALES} attendues au minimum.`,
	);
	console.error(
		'Cinq rangées portaient une valeur= le 13/12/2026 (#3445).\n' +
			"Un relevé qui s'effondre signale que le contrôle a cessé de voir — pas que le\n" +
			'défaut a disparu (`standards/04-fiabilite-des-controles.md` §2).',
	);
	process.exit(1);
}

if (erreurs.length) {
	console.error('✗ Section Workflow décorative — le champ se voit et ne part pas :\n');
	for (const e of erreurs) console.error(`  • ${e}`);
	console.error(
		"\n🔴 Le cadre interdit d'ouvrir un champ que le serveur ne consomme pas ; il\n" +
			"   interdit tout autant d'afficher un champ que le formulaire n'envoie pas.\n" +
			'   Soit la charge utile le porte, soit la rangée passe en `lecture`.\n',
	);
	process.exit(1);
}

console.log(
	`✓ Workflow : ${lues} balise(s) lue(s), ${rangees} rangée(s) à valeur= jugée(s) dans ` +
		`${fichiers.length} fichier(s) — chaque rangée modifiable est présente dans une charge utile.`,
);
