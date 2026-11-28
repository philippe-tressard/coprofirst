/**
 * Copier un texte dans le presse-papiers — `BoutonLien` (🔗) et le menu « Partager »
 * d'une affaire (`MenuPartage`, #3164) : un geste, une écriture.
 *
 * Le presse-papiers est refusé hors contexte sécurisé et par certains navigateurs
 * embarqués (celui d'une application de messagerie, par exemple — exactement là où
 * l'on veut coller un lien). Le repli n'est pas décoratif : sans lui, le geste
 * échoue en silence là où il sert le plus.
 */
export async function copierTexte(texte: string): Promise<boolean> {
	try {
		await navigator.clipboard.writeText(texte);
		return true;
	} catch {
		const zone = document.createElement('textarea');
		zone.value = texte;
		zone.setAttribute('readonly', '');
		zone.style.position = 'fixed';
		zone.style.opacity = '0';
		document.body.appendChild(zone);
		zone.select();
		const copie = document.execCommand('copy');
		document.body.removeChild(zone);
		return copie;
	}
}

/** L'adresse ABSOLUE d'un chemin du site : un lien relatif collé dans un SMS ne mène nulle part. */
export function adresseAbsolue(chemin: string): string {
	return new URL(chemin, window.location.origin).href;
}
