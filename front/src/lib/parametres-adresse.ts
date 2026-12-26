/**
 * Retirer de l'adresse affichée un paramètre qui a servi (#4130) : la fiche d'un arrivant ouvre
 * une vente ou un bail prérempli par `?acheteur=` ou `?locataire=&lot=`. Le geste fait ou annulé,
 * recharger la page rouvrirait la saisie d'une vente déjà enregistrée.
 */
import { replaceState } from '$app/navigation';
import { page } from '$app/state';

export function retirerDeLAdresse(...parametres: string[]): void {
	const url = new URL(window.location.href);
	if (!parametres.some((p) => url.searchParams.has(p))) return;
	for (const p of parametres) url.searchParams.delete(p);
	replaceState(url, page.state);
}
