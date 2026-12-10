/**
 * Les variables qu'un modèle d'e-mail annonce (`variables_disponibles`) — sorti de
 * `OngletModelesEmail.svelte` le 10/12/2026 (#3301), que sa traduction faisait passer
 * au-dessus du plafond de modularité. C'est du calcul sur la donnée, pas de l'écran.
 */

//  `variables_disponibles` est un tableau JSON en base — `'["civilite", "nom"]'`.
//  L’écran « Designs » le découpait sur les VIRGULES et affichait donc
//  `{{ ["civilite" }}`, crochets et guillemets compris. Le défaut est corrigé
//  en le fusionnant ici (19/08/2026) plutôt que recopié : on analyse le JSON, et
//  on ne retombe sur la virgule que pour une valeur ancienne écrite à plat.
//  🔴 Le dédoublonnage n'est PAS un artifice pour satisfaire `svelte/require-each-key`.
//  Annoncer deux fois la même variable disponible est un défaut d'affichage à
//  part entière — et c'est ce qui rendait la clé impossible : `variables_disponibles`
//  est du texte libre en base (JSON, ou liste à plat pour les valeurs héritées),
//  donc rien n'y garantissait l'unicité. Le corriger à la source rend la clé
//  sûre en même temps, au lieu de choisir entre les deux.
const unique = (v: string[]): string[] => [...new Set(v)];

export function variablesDeModele(brut: string | null | undefined): string[] {
	const texte = (brut ?? '').trim();
	if (!texte) return [];
	try {
		const lu = JSON.parse(texte);
		if (Array.isArray(lu)) return unique(lu.map((v) => String(v).trim()).filter(Boolean));
	} catch {
		/* valeur héritée, écrite à plat */
	}
	return unique(
		texte
			.split(',')
			.map((v) => v.trim())
			.filter(Boolean),
	);
}
