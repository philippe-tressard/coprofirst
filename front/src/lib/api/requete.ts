/** Les critères non vides en requête d'adresse, `?` compris — vide sans critère (#4428). */
export function requeteDe(criteres: object): string {
	const params = new URLSearchParams();
	for (const [cle, valeur] of Object.entries(criteres)) {
		const texte = typeof valeur === 'string' ? valeur.trim() : '';
		if (texte) params.set(cle, texte);
	}
	const suite = params.toString();
	return suite ? `?${suite}` : '';
}
