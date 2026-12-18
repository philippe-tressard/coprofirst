/**
 *  Ce qu'un texte COLLÉ perd en entrant dans un éditeur sans titres.
 *
 *  ## Pourquoi (18/12/2026, demandé à l'écran)
 *
 *  Un dossier dont le texte venait d'un document extérieur s'affichait, dans sa
 *  carte repliée, en grands caractères gras à empattements : le collage avait
 *  apporté des `<h1>`/`<h2>`. La barre d'une description ne propose ni titre ni
 *  filet (`RichEditor`, prop `titres`), mais le schéma de l'éditeur — le
 *  `StarterKit` — les connaît, et un collage gardait ce que la barre refuse.
 *  Les titres reçoivent ensuite la police des titres du site (`socle.css`) :
 *  trois lignes d'aperçu devenaient un bandeau.
 *
 *  Philippe a tranché : **un texte collé n'apporte que ce que la barre permet**
 *  (gras, italique, souligné, listes, liens…). Le titre devient un paragraphe —
 *  son texte et ses mises en valeur restent —, le filet disparaît.
 *
 *  ## Pourquoi au collage, et pas dans le schéma
 *
 *  Retirer les titres du schéma les aplatirait AUSSI au chargement d'un texte
 *  enregistré : or la synthèse d'un contrat, écrite par l'assistant, pose un
 *  `<h3>` par section et se corrige dans un éditeur de description (#992,
 *  `api/tests/test_consigne_balises.py`). Ce qui entre par le presse-papiers est
 *  la seule voie visée.
 *
 *  ⚠️ `DOMParser` en `text/html` rend un document INERTE : aucun script ne s'y
 *  exécute, aucune image ne s'y charge. L'assainissement reste celui du rendu
 *  (`#lib/sanitize`) et de l'API (`utils/html_sur`) ; ceci n'est pas une porte
 *  de sécurité, seulement de mise en forme.
 */

/** Les blocs que seul un éditeur `titres` admet. */
const TITRES = 'h1, h2, h3, h4, h5, h6';

/**
 *  Le HTML collé, ses titres rendus en paragraphes et ses filets retirés.
 *  Branché sur `transformPastedHTML` de l'éditeur (`RichEditor`).
 */
export function aplatirTitresColles(html: string): string {
	const doc = new DOMParser().parseFromString(html, 'text/html');
	for (const titre of doc.body.querySelectorAll(TITRES)) {
		const paragraphe = doc.createElement('p');
		paragraphe.append(...titre.childNodes);
		titre.replaceWith(paragraphe);
	}
	for (const filet of doc.body.querySelectorAll('hr')) filet.remove();
	return doc.body.innerHTML;
}
