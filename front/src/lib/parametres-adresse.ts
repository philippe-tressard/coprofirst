/**
 * Retirer de l'adresse affichée un paramètre qui a servi (#4130) : la fiche d'un arrivant ouvre
 * une vente ou un bail prérempli par `?acheteur=` ou `?locataire=&lot=`. Le geste fait ou annulé,
 * recharger la page, ou y revenir par « Précédent », rouvrirait une saisie déjà enregistrée — d'où
 * une vraie navigation : l'adresse seulement affichée laisse l'ancienne dans l'historique.
 */
import { goto } from '$app/navigation';

export function retirerDeLAdresse(...parametres: string[]): void {
	const url = new URL(window.location.href);
	if (!parametres.some((p) => url.searchParams.has(p))) return;
	for (const p of parametres) url.searchParams.delete(p);
	goto(url, { replace: true, reset: false });
}
