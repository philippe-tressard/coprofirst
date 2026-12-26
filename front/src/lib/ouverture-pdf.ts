/**
 * **Demander un PDF, le dire pendant qu'il se prépare, l'ouvrir une fois prêt** (#4099).
 *
 * ## Pourquoi (26/12/2026, demandé par l'utilisateur)
 *
 * Un PDF se compose en une à vingt secondes. Le guide et les consignes s'ouvraient
 * dans un onglet blanc, les fiches ne disaient rien : le clic paraissait perdu, et l'on
 * recliquait. L'écran demande donc le fichier lui-même : le sablier clignote sur le
 * bouton (`IconeAttente`), un second clic ne relance rien, et le PDF s'ouvre à la fin.
 *
 * ```svelte
 * const pdf = ouverturePdf();
 * …
 * <a href={adresse} aria-busy={$pdf.has(adresse)} on:click={(e) => pdf.suivre(e, adresse)}>
 * 	<IconeAttente enCours={$pdf.has(adresse)}>…</IconeAttente> …
 * </a>
 * <button on:click={() => pdf.ouvrir(cr.id, () => pointsConseil.pdf(cr.point_id))}>
 * ```
 *
 * Un lien garde son `href` : le clic du milieu, « ouvrir dans un onglet » et la copie
 * de l'adresse restent au navigateur.
 *
 * ## ⚠️ Un onglet ouvert APRÈS une attente peut être refusé
 *
 * Un navigateur n'ouvre un onglet que dans les secondes qui suivent un clic. Au-delà
 * (le guide), on ne tente rien : une boîte « Votre PDF est prêt » l'ouvre, et ce
 * clic-là suffit. Site posé sur l'écran d'accueil d'un iPhone : le fichier est remis au
 * système, qui le montre sans attendre de clic, avec « fermer » et « partager » (vérifié
 * sous iOS 26.5, où l'onglet marche aussi ; versions plus anciennes : non vérifié).
 *
 * 🔒 `npm run lint:attente-pdf` · `e2e/attente-pdf.spec.ts`.
 */
import { get, writable, type Readable } from 'svelte/store';
import { lireFichier, type FichierRecu } from '#lib/api/client.ts';
import { estEcranAccueil } from '#lib/appareil.ts';
import { confirmer } from '#lib/confirmation.ts';
import { messageErreur } from '#lib/erreurs.ts';
import { enregistrerFichier } from '#lib/fichiers.ts';
import { t as traduction } from '#lib/i18n/index.ts';
import { toast } from '#lib/components/Toast.svelte';

/** Ce qui distingue un PDF d'un autre sur l'écran : son adresse, l'identifiant de sa ligne. */
type Cle = string | number;

export interface OuverturePdf extends Readable<ReadonlySet<Cle>> {
	/** Demande le PDF par `produire`, puis l'ouvre. Sans effet s'il se prépare déjà. */
	ouvrir(cle: Cle, produire: () => Promise<FichierRecu>): Promise<void>;
	/** Le clic d'un lien vers un PDF : l'adresse sert de clé. */
	suivre(e: MouseEvent, adresse: string): void;
}

/** L'onglet, si le navigateur le permet encore. */
function ouvrirOnglet(url: string): boolean {
	//  Le tenter hors délai afficherait l'avertissement « fenêtre bloquée ».
	if (navigator.userActivation?.isActive === false) return false;
	return window.open(url, '_blank') !== null;
}

async function montrer({ contenu, nom }: FichierRecu): Promise<void> {
	if (estEcranAccueil(navigator, false)) {
		enregistrerFichier(contenu, nom);
		return;
	}
	//  Jamais révoquée : l'onglet la relit pour recharger ou enregistrer le PDF. Elle
	//  disparaît avec la page.
	const url = URL.createObjectURL(contenu);
	if (ouvrirOnglet(url)) return;
	const t = get(traduction);
	const voulu = await confirmer({
		titre: t('Votre PDF est prêt'),
		message: t('Sa préparation a pris un peu de temps : il ne reste qu’à l’ouvrir.'),
		libelleConfirmer: t('Ouvrir le PDF'),
		libelleAnnuler: t('Fermer'),
	});
	//  Un navigateur réglé pour refuser tout onglet : le fichier, plutôt que rien.
	if (voulu && !ouvrirOnglet(url)) enregistrerFichier(contenu, nom);
}

/** Les PDF que l'écran prépare : un magasin de leurs clés, et les deux gestes. */
export function ouverturePdf(): OuverturePdf {
	const enCours = writable<ReadonlySet<Cle>>(new Set());

	async function ouvrir(cle: Cle, produire: () => Promise<FichierRecu>) {
		if (get(enCours).has(cle)) return;
		enCours.update((s) => new Set(s).add(cle));
		let recu: FichierRecu;
		try {
			recu = await produire();
		} catch (e) {
			const t = get(traduction);
			toast('error', messageErreur(e, t('Export PDF impossible')));
			return;
		} finally {
			enCours.update((s) => new Set([...s].filter((c) => c !== cle)));
		}
		await montrer(recu);
	}

	return {
		subscribe: enCours.subscribe,
		ouvrir,
		suivre(e, adresse) {
			if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
			e.preventDefault();
			void ouvrir(adresse, () => lireFichier(adresse));
		},
	};
}
