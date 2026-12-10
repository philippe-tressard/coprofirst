/**
 * La DOUBLURE de `#lib/i18n` pour les contrôles qui exécutent un module de formats hors
 * de Vite (#3299) — `check-formats` (`utils.ts`), `check-jour-paris` (`date.ts`).
 *
 * Ces modules lisent la locale par `localeCourante()`, importée de `#lib/i18n`, que Node
 * ne résout pas depuis une source transpilée. La doublure prend la place de l'import : la
 * locale vaut `fr-FR`, et `poserLocale` la déplace pour un cas anglais. Écrite une fois :
 * les deux contrôles la recopiaient.
 */
const IMPORT = "import { localeCourante } from '#lib/i18n/index.ts';";

const DOUBLURE =
	"let localeEssai = 'fr-FR';\n" +
	'const localeCourante = () => localeEssai;\n' +
	'export const poserLocale = (l) => {\n\tlocaleEssai = l;\n};\n';

/** La source, son import de `#lib/i18n` remplacé par la doublure — ou ajoutée en tête. */
export function avecDoublureDeLangue(source) {
	return DOUBLURE + source.replace(IMPORT, '');
}
