/**
 * Le geste **« voir avant d'envoyer »**, écrit une fois pour tous les écrans qui
 * diffusent (#498).
 *
 * ## Pourquoi un module et pas quelques lignes dans le formulaire
 *
 * Neuf formulaires cochent des canaux de diffusion (`CanauxNotification` en
 * porte huit, l'annonce de hall le neuvième). Écrire l'ouverture, le chargement
 * et les trois sorties dans chacun, c'est neuf états à tenir cohérents — et
 * `standards/02` §2 dit ce qui arrive ensuite.
 *
 * Il est né du garde-fou de modularité : l'aperçu ajoutait 77 lignes à
 * `FormulaireTicket.svelte`, déjà au-dessus de 500. Le contrôle a donc imposé
 * tout de suite la forme partagée qu'il aurait fallu écrire au deuxième écran.
 *
 * ## Ce qu'il ne fait PAS
 *
 * 🔴 Il ne compose rien. Le message est rendu **par le serveur**, avec les mêmes
 * fonctions que l'envoi. Un aperçu reconstruit côté écran deviendrait faux à la
 * première évolution d'un gabarit, et personne ne s'en apercevrait — puisque
 * c'est justement l'aperçu qu'on regarderait pour le vérifier (`standards/04` §14).
 *
 * ## Usage
 *
 * ```svelte
 * const apercu = creerApercu(() => ticketsApi.apercuDiffusion(brouillon));
 * // …
 * {#if $apercu.ouvert}
 *   <ApercuDiffusionModale apercu={$apercu.donnees} chargement={$apercu.chargement} … />
 * {/if}
 * ```
 */
import { get, writable, type Readable } from 'svelte/store';
import { type ApercuDiffusion } from '#lib/api/index.ts';
import { messageErreur } from '#lib/erreurs.ts';
import { toast } from '#lib/components/Toast.svelte';
import { t as traduction } from '#lib/i18n/index.ts';

export interface EtatApercu {
	ouvert: boolean;
	chargement: boolean;
	donnees: ApercuDiffusion | null;
}

export interface Apercu extends Readable<EtatApercu> {
	/** Demande la composition au serveur et ouvre la modale. */
	ouvrir: () => Promise<void>;
	/** Ferme sans rien envoyer — la saisie de l'appelant reste intacte. */
	fermer: () => void;
}

/**
 * Comment une Suite (`EvolForm`) demande l'APERÇU de ce qui partira : la saisie est
 * PASSÉE à l'appelant, elle n'est pas lue depuis l'extérieur. Le formulaire tient son
 * état ; une fermeture posée chez l'appelant lirait des valeurs vides — première
 * tentative, corrigée avant d'être livrée.
 *
 * 🔴 Fournie par l'APPELANT, jamais codée dans le formulaire : il sert quatre écrans
 * (ticket, actualité, calendrier, espace CS), et chacun compose son message avec ses
 * propres modèles. Un aperçu écrit dans le formulaire ne pourrait montrer qu'un seul
 * des quatre — donc mentir sur les trois autres.
 *
 * ⚠️ AJOUTÉ le 19/08/2026 après un signalement : l'aperçu n'existait qu'à la création
 * d'un ticket, et l'utilisateur l'a découvert en COMMENTANT — case « envoyer au
 * syndic » cochée, rien ne s'est ouvert. Une fonctionnalité livrée à moitié ne se lit
 * pas « la suite arrive », elle se lit « cassée », et c'est la lecture juste du côté
 * de l'écran.
 */
export type DemandeApercuSuite = (saisie: {
	contenu: string;
	fichiers_urls: string[];
	whatsapp: boolean;
	syndic: boolean;
	cs: boolean;
}) => Promise<ApercuDiffusion>;

const VIDE: EtatApercu = { ouvert: false, chargement: false, donnees: null };

export function creerApercu(charger: () => Promise<ApercuDiffusion>): Apercu {
	const { subscribe, set } = writable<EtatApercu>({ ...VIDE });

	async function ouvrir() {
		set({ ouvert: true, chargement: true, donnees: null });
		try {
			set({ ouvert: true, chargement: false, donnees: await charger() });
		} catch (e) {
			//  🔴 Un aperçu indisponible ne BLOQUE pas la diffusion : l'objet reste
			//  le but, l'aperçu est un confort. On referme et on le dit, plutôt que
			//  de retenir l'utilisateur devant une modale vide dont il ne saurait
			//  pas quoi faire.
			set({ ...VIDE });
			const t = get(traduction);
			toast('error', messageErreur(e, t("Aperçu indisponible — l'envoi reste possible.")));
		}
	}

	return { subscribe, ouvrir, fermer: () => set({ ...VIDE }) };
}
