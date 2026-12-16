/**
 * L'ENREGISTREMENT d'une affaire — actualité comprise —, créée ou corrigée par
 * `FormulaireTicket` : l'accord demandé avant d'écrire, puis l'écriture et ce
 * qu'elle annonce.
 *
 * Extrait du formulaire le 13/12/2026 (#3459) : il collait à son plafond de 500
 * lignes sur ses six derniers commits. Le formulaire garde la validation de la
 * saisie, la charge utile qu'il en compose, l'aperçu de diffusion, l'attente
 * (`loading`) et ses événements ; ce
 * module ne tient que les deux temps du geste « Enregistrer », dans leur ordre.
 */
import { tickets as ticketsApi, type Ticket } from '#lib/api/index.ts';
import { toast } from '#lib/components/Toast.svelte';
import { confirmer } from '#lib/confirmation.ts';
import { demanderFusion, SANS_FUSION, type DemandeFusion } from '#lib/fusion-affaires.ts';
import { alerteCorrection, type SaisieAffaire } from '#lib/formulaire-affaire.ts';
import type { Traduire } from '#lib/i18n/index.ts';

/**
 * L'accord avant d'écrire — `null` si l'auteur renonce, et rien ne part.
 *
 * 🔴 Ce qu'une correction EFFACE (23/09/2026) et QUI LIRA l'affaire et tout son fil
 * (29/09/2026) : dit avant, rien ne part sans accord. Puis, à la clôture, la demande
 * de fusion (`demanderFusion`, #1704). Une création n'a ni l'un ni l'autre.
 */
export async function accordAvantEnregistrement(
	ticket: Ticket | null,
	saisie: SaisieAffaire,
	statut: string,
	t: Traduire,
): Promise<DemandeFusion | null> {
	const alerte = ticket && (await alerteCorrection(ticket, saisie, t));
	if (alerte && !(await confirmer({ ...alerte, libelleConfirmer: t('Enregistrer') }))) return null;
	return ticket ? await demanderFusion(ticket, statut) : SANS_FUSION;
}

/**
 * L'écriture — `PATCH` d'une correction, `POST` d'une création —, annoncée par un
 * toast qui nomme l'objet (`objet`, le libellé de sa déclaration, déjà traduit par
 * l'appelant). La charge utile vient du formulaire, qui la compose de sa saisie
 * (`chargeUtileAffaire`, que `lint:diffusion-auteur` lit chez lui). Rend l'affaire
 * servie ; une erreur remonte à l'appelant, qui la dit.
 */
export async function enregistrerAffaire(
	ticket: Ticket | null,
	charge: Record<string, unknown>,
	demande: DemandeFusion,
	nom: { objet: string; actualite: boolean },
	t: Traduire,
): Promise<Ticket> {
	if (ticket) {
		const maj = await ticketsApi.update(ticket.id, { ...charge, ...demande });
		//  Le genre suit l'objet : « Actualité modifiée », « Dossier modifié » (#3643).
		toast(
			'success',
			nom.actualite
				? t('{objet} modifiée', { objet: nom.objet })
				: t('{objet} modifié', { objet: nom.objet }),
		);
		return maj;
	}
	const cree = await ticketsApi.create(charge);
	const nomme = { objet: nom.objet, numero: cree.numero };
	toast('success', nom.actualite ? t('{objet} publiée', nomme) : t('{objet} {numero} créé', nomme));
	return cree;
}
