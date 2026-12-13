/**
 * Une donnée de référence « chargée une fois, partagée partout » (#3455).
 *
 * La mécanique était écrite trois fois — `stores/perimetres`, `stores/equipements`,
 * `stores/assistant` —, et les copies avaient divergé sur le seul point qui compte :
 * `rechargerEquipements` propageait son échec (#816), `rechargerPerimetres` l'avalait,
 * et l'onglet d'administration des périmètres annonçait « Aucun périmètre » en
 * invitant à recréer ce qui existe.
 *
 * Deux portes, deux contrats :
 * - `charger(force?)` sert l'AFFICHAGE : les appels concurrents partagent la même
 *   promesse, et un échec ne se propage pas — l'écran retombe sur son libellé brut
 *   (`surEchec` dit ce qui en tient lieu) ;
 * - `recharger()` sert l'ADMINISTRATION : il PROPAGE son échec, car un écran qui
 *   écrit ne doit jamais prendre une lecture manquée pour une liste vide.
 */

export interface OptionsChargeUneFois {
	/** Ce que le magasin devient quand la lecture d'affichage échoue. */
	surEchec?: () => void;
	/** Vrai : un échec compte comme chargé, on ne réessaie qu'à `force` ou après `oublier`. */
	retenirEchec?: boolean;
}

export interface ChargeUneFois<T> {
	charger: (force?: boolean) => Promise<void>;
	recharger: () => Promise<T>;
	oublier: () => void;
}

export function chargeUneFois<T>(
	lire: () => Promise<T>,
	poser: (valeur: T) => void,
	options: OptionsChargeUneFois = {},
): ChargeUneFois<T> {
	let charge = false;
	let enCours: Promise<void> | null = null;

	async function recharger(): Promise<T> {
		const valeur = await lire();
		poser(valeur);
		charge = true;
		return valeur;
	}

	function charger(force = false): Promise<void> {
		if (charge && !force) return Promise.resolve();
		if (enCours && !force) return enCours;
		const promesse: Promise<void> = (async () => {
			try {
				await recharger();
			} catch {
				options.surEchec?.();
				if (options.retenirEchec) charge = true;
			}
		})().finally(() => {
			//  Un rechargement forcé a pu prendre la place entre-temps : ne pas l'effacer.
			if (enCours === promesse) enCours = null;
		});
		enCours = promesse;
		return promesse;
	}

	function oublier(): void {
		charge = false;
		enCours = null;
	}

	return { charger, recharger, oublier };
}
