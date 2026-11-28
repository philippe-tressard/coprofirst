/**
 * Où poser une bulle NÉE d'une icône de carte — la suite du 🔗 (`BoutonLien`) et le
 * menu « Partager » d'une affaire (`MenuPartage`, #3164).
 *
 * Fixée à l'écran (`use:portail`), sous l'icône, alignée sur son bord droit. 🔴 Elle se
 * RETOURNE au-dessus quand elle sortirait par le bas : fermée au défilement, elle était
 * alors hors d'atteinte — une carte au bas d'un téléphone suffisait (trouvé avec #2165).
 * 🔒 `e2e/partage-courriel-champ.spec.ts`, profil mobile.
 */
export type PositionBulle = { haut: number; droite: number; dessus?: boolean };

/** Sous l'icône — avant de connaître la hauteur de la bulle. */
export function sousLIcone(icone: HTMLElement): PositionBulle {
	const r = icone.getBoundingClientRect();
	return { haut: r.bottom + 6, droite: Math.max(8, window.innerWidth - r.right) };
}

/** Au-dessus de l'icône si la bulle (de `hauteur` px) sortirait par le bas. */
export function retournee(pos: PositionBulle, icone: HTMLElement, hauteur: number): PositionBulle {
	if (pos.haut + hauteur <= window.innerHeight - 8) return pos;
	const r = icone.getBoundingClientRect();
	return { ...pos, haut: Math.max(8, r.top - 6 - hauteur), dessus: true };
}
