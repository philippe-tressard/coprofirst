//  ⏸ La coche « stand-by » d'une Suite (#4298) : ce qui part au serveur, et ce qu'il
//  manque pour l'envoyer. La règle elle-même vit dans `api/app/utils/stand_by.py`.

export type ChampsStandBy = { stand_by?: boolean; stand_by_reprise?: string };

/** Rien à dire si la coche n'a pas bougé ; un changement d'état l'ayant levée, la garder la repose. */
export function champsStandBy(
	initial: string | null,
	coche: boolean,
	reprise: string,
	etatChange: boolean,
): ChampsStandBy {
	if (coche && (etatChange || reprise !== initial)) {
		return { stand_by: true, stand_by_reprise: reprise || undefined };
	}
	//  Après un changement d'état, le serveur a déjà levé la pause.
	if (!coche && initial && !etatChange) return { stand_by: false };
	return {};
}
