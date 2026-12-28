/**
 * La liste de lots proposée au conseil a changé entre-temps : le serveur refuse de la confirmer
 * (`utils/lots_du_nom`, `utils/arrivee_societe`), et la liste affichée doit se relire sur place
 * (#4297). Le geste qui reçoit le refus le signale, la liste à l'écran se relit ; les cases
 * encore proposées restent cochées (`LignesProposees`). Une panne de réseau ne porte aucun code :
 * elle ne relit rien.
 */
import { ApiError } from '#lib/api/index.ts';
import { REFUS } from '#lib/api/refus.ts';
import { get, writable } from 'svelte/store';

const refusRecus = writable(0);

/** À appeler avec l'échec d'une confirmation de lots. */
export function signalerListePerimee(e: unknown): void {
	if (
		e instanceof ApiError &&
		(e.code === REFUS.lotsDuNomPerimes || e.code === REFUS.lotsSocietePerimes)
	)
		refusRecus.update((n) => n + 1);
}

/** Relit à chaque refus reçu désormais ; rend de quoi se désabonner. */
export function apresListePerimee(relire: () => unknown): () => void {
	const deja = get(refusRecus);
	return refusRecus.subscribe((n) => {
		if (n > deja) void relire();
	});
}
