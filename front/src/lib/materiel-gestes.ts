/**
 * Les GESTES sur une clé ou un matériel (#4362) : prendre, rendre, confier, perdre, vérifier.
 * Et sur le stock d'un consommable (#4415) : en prendre, en remettre.
 *
 * Écrits une fois pour la carte repliée et la carte ouverte. Chacun remplace la fiche par
 * celle que le serveur rend. Un geste en cours en refuse un second sur la même fiche : deux
 * appuis sur « Je prends » sortiraient deux exemplaires.
 *
 * Refusé (un autre membre du conseil l'a pris entre-temps), la liste se relit : elle était
 * périmée.
 */
import { get, writable, type Readable } from 'svelte/store';
import {
	materiel as materielApi,
	type Detention,
	type ObjetCommun,
	type RemiseObjet,
} from '#lib/api/index.ts';
import { toast } from '#lib/components/Toast.svelte';
import { confirmer } from '#lib/confirmation.ts';
import { fmtDate } from '#lib/date.ts';
import { tenter } from '#lib/erreurs.ts';
import { t as traduction, type Traduire } from '#lib/i18n/index.ts';
import { ouSeRange } from '#lib/materiel.ts';
import { fmtNombre } from '#lib/utils.ts';

export interface GestesObjet {
	/** La fiche dont un geste est en cours : ses boutons se figent. */
	enCours: Readable<number | null>;
	/** « Je prends » — de sa place, ou des mains de qui l'avait. */
	prendre(o: ObjetCommun, de?: Detention): Promise<boolean>;
	rendre(o: ObjetCommun, d: Detention): Promise<boolean>;
	confier(o: ObjetCommun, remise: RemiseObjet): Promise<boolean>;
	/** `null` : garde permanente. */
	changerRetour(o: ObjetCommun, d: Detention, jour: string | null): Promise<boolean>;
	/** « J'en prends » : un de moins au stock, sans retour attendu. */
	consommer(o: ObjetCommun): Promise<boolean>;
	/** `nombre` : ce qu'on ajoute au stock. */
	reapprovisionner(o: ObjetCommun, nombre: number): Promise<boolean>;
	/** La tournée : je l'ai sous les yeux. */
	vu(o: ObjetCommun): Promise<boolean>;
	/** L'exemplaire que quelqu'un avait ; sans lui, un qui n'est plus à sa place. */
	perdre(o: ObjetCommun, d?: Detention): Promise<boolean>;
	retrouver(o: ObjetCommun): Promise<boolean>;
	panne(o: ObjetCommun, enPanne: boolean): Promise<boolean>;
}

export function gestesObjet(
	remplacer: (maj: ObjetCommun) => void,
	relire: () => Promise<void>,
): GestesObjet {
	const enCours = writable<number | null>(null);

	async function faire(
		o: ObjetCommun,
		action: () => Promise<ObjetCommun>,
		annonce: (maj: ObjetCommun, t: Traduire) => string,
	): Promise<boolean> {
		if (get(enCours) !== null) return false;
		enCours.set(o.id);
		const fait = await tenter(async () => {
			const maj = await action();
			remplacer(maj);
			toast('success', annonce(maj, get(traduction)));
		});
		if (!fait && navigator.onLine) await tenter(relire);
		enCours.set(null);
		return fait;
	}

	return {
		enCours,
		prendre: (o, de) =>
			faire(
				o,
				() => materielApi.prendre(o.id, de ? { detention_id: de.id } : {}),
				(maj, t) =>
					t('{repere} : retour attendu le {date}', {
						repere: o.repere,
						//  Le plus récent : on peut en avoir déjà un autre en main.
						date: fmtDate(maj.sorties.findLast((d) => d.moi)?.retour_prevu),
					}),
			),
		rendre: (o, d) =>
			faire(
				o,
				() => materielApi.rendre(d.id),
				(maj, t) =>
					t('{repere} est rendu : {rangement}', {
						repere: o.repere,
						rangement: ouSeRange(maj),
					}),
			),
		confier: (o, remise) =>
			faire(
				o,
				() => materielApi.confier(o.id, remise),
				(_maj, t) => t('{repere} est confié', { repere: o.repere }),
			),
		changerRetour: (o, d, jour) =>
			faire(
				o,
				() => materielApi.changerRetour(d.id, jour),
				(_maj, t) =>
					jour
						? t('{repere} : retour attendu le {date}', { repere: o.repere, date: fmtDate(jour) })
						: t('{repere} : garde permanente', { repere: o.repere }),
			),
		consommer: (o) =>
			faire(
				o,
				() => materielApi.consommer(o.id),
				(maj, t) =>
					maj.quantite
						? t('{repere} : il en reste {n}', {
								repere: o.repere,
								n: fmtNombre(maj.quantite),
							})
						: t('{repere} : le stock est épuisé', { repere: o.repere }),
			),
		reapprovisionner: (o, nombre) =>
			faire(
				o,
				() => materielApi.reapprovisionner(o.id, nombre),
				(maj, t) => t('{repere} : {n} en stock', { repere: o.repere, n: fmtNombre(maj.quantite) }),
			),
		vu: (o) =>
			faire(
				o,
				() => materielApi.vu(o.id),
				(_maj, t) => t('{repere} : vu aujourd’hui', { repere: o.repere }),
			),
		async perdre(o, d) {
			const t = get(traduction);
			const oui = await confirmer({
				titre: t('Introuvable'),
				message: d
					? t('{nom} a perdu {repere} ? L’exemplaire ne compte plus parmi ceux qui restent.', {
							nom: d.nom,
							repere: o.repere,
						})
					: t(
							'Un exemplaire de {repere} n’est plus à sa place ? Il ne compte plus parmi ceux qui restent.',
							{ repere: o.repere },
						),
				libelleConfirmer: t('Déclarer perdu'),
				danger: true,
			});
			if (!oui) return false;
			return faire(
				o,
				() => materielApi.perdre(o.id, d?.id ?? null),
				(_maj, t) => t('{repere} : un exemplaire perdu', { repere: o.repere }),
			);
		},
		retrouver: (o) =>
			faire(
				o,
				() => materielApi.retrouver(o.id),
				(_maj, t) => t('{repere} est retrouvé', { repere: o.repere }),
			),
		panne: (o, enPanne) =>
			faire(
				o,
				() => materielApi.update(o.id, { en_panne: enPanne }),
				(_maj, t) =>
					enPanne
						? t('{repere} est noté en panne', { repere: o.repere })
						: t('{repere} fonctionne de nouveau', { repere: o.repere }),
			),
	};
}
