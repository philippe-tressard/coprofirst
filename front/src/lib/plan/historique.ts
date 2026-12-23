//  Annuler et rétablir dans l'éditeur du plan (#3931) — PUR.
export interface Historique<T> {
	present: T;
	passe: T[];
	futur: T[];
}

/** Au-delà, les plus anciens s'oublient. */
const PROFONDEUR = 100;

export const historiqueDe = <T>(present: T): Historique<T> => ({ present, passe: [], futur: [] });

export const avancer = <T>(h: Historique<T>, present: T): Historique<T> => ({
	present,
	passe: [...h.passe, h.present].slice(-PROFONDEUR),
	futur: [],
});

export function annuler<T>(h: Historique<T>): Historique<T> {
	if (!h.passe.length) return h;
	return { present: h.passe.at(-1)!, passe: h.passe.slice(0, -1), futur: [h.present, ...h.futur] };
}

export function retablir<T>(h: Historique<T>): Historique<T> {
	if (!h.futur.length) return h;
	return { present: h.futur[0], passe: [...h.passe, h.present], futur: h.futur.slice(1) };
}
