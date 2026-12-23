/**
 * Le nom d'un lot **et son bâtiment**, sur une ligne — « Bât. 1 / Logement 321 (lot 312) »,
 * « Place 50 (lot 490) » pour un lot sans bâtiment (#3975).
 *
 * Le nom est SERVI (`nom_du_lot`, `api/app/utils/libelles_lot.py`) : la porte ou la place
 * d'abord, le numéro de lot ensuite. Aucun écran ne le recompose depuis `numero`
 * (🔒 `npm run lint:nom-lot`). Sept écrans posaient « Bât. 1 / 490 » à la main, où 490
 * n'est écrit nulle part sur la place.
 */
export function lotSitue(batiment: string | null | undefined, nom: string | null | undefined) {
	return batiment ? `${batiment} / ${nom ?? '—'}` : (nom ?? '—');
}
