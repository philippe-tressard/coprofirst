/**
 * Le nom d'un lot **et son bâtiment**, sur une ligne — « Bât. 1 / Logement 321 (lot 312) »,
 * « Parking 50 (lot 490) » pour un lot sans bâtiment (#3975).
 *
 * Le nom est SERVI (`nom_du_lot`, `api/app/utils/libelles_lot.py`) : la porte ou la place
 * d'abord, le numéro de lot ensuite. Aucun écran ne le recompose depuis `numero`
 * (🔒 `npm run lint:nom-lot`). Sept écrans posaient « Bât. 1 / 490 » à la main, où 490
 * n'est écrit nulle part sur la place.
 *
 * Le bâtiment est celui qui SITUE le lot, servi lui aussi (`batiment_situation`, #4022) : celui
 * de l'acte, sinon celui dont l'ascenseur le dessert. `batiment_nom` tait les parkings.
 */
export function lotSitue(batiment: string | null | undefined, nom: string | null | undefined) {
	return batiment ? `${batiment} / ${nom ?? '—'}` : (nom ?? '—');
}

/** Mes lots en pastilles (`ChoixPastilles` parle en chaînes) : la fiche d'un lot, et son plan. */
export function pastillesDeLots(
	lots: { id: number; batiment_situation?: string | null; nom_du_lot?: string | null }[],
) {
	return lots.map((l) => ({
		val: String(l.id),
		label: lotSitue(l.batiment_situation, l.nom_du_lot),
	}));
}
