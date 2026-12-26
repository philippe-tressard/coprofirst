/**
 * L'arrivée ou l'achat déclaré par une personne (#4130) : les questions de chaque profil, ce que
 * l'écran tient, ce qui part au serveur et ce qui se relit. Quatre écrans posent ou montrent ces
 * questions — inscription, profil, validation d'un compte, fiche d'une personne.
 *
 * Emménager et acheter sont deux questions : un bailleur achète sans emménager. Une réponse
 * laissée vide reste « non précisé » : jamais une réponse supposée.
 */
import type { ArriveeDeclaree, ArriveeSaisie, NatureBien } from '#lib/api/index.ts';
import { fmtDate } from '#lib/date.ts';
import type { Traduire } from '#lib/i18n/index.ts';

export const NATURES: readonly NatureBien[] = ['logement', 'cave', 'parking'];

/** '' : sans réponse. */
export type Reponse = '' | 'oui' | 'non';

export interface ArriveeEnSaisie {
	emmenage: string;
	achat: string;
	date: string;
	ancien: string;
	plusieurs: string;
	interphone: string;
	enSociete: string;
	societe: string;
	biens: Record<NatureBien, { coche: boolean; numero: string }>;
}

/** Ce qu'on demande à ce profil. Syndic, mandataire et aidant : rien. */
export function questionsDe(statut: string | null | undefined) {
	const locataire = statut === 'locataire';
	const resident = statut === 'copropriétaire_résident';
	const copro = resident || statut === 'copropriétaire_bailleur';
	return { emmenage: locataire || resident, achat: copro, aucune: !locataire && !copro };
}

export const nomDuBien = (nature: NatureBien, t: Traduire): string =>
	({ logement: t('Logement'), cave: t('Cave'), parking: t('Parking') })[nature];

const enReponse = (v: boolean | null | undefined): Reponse =>
	v === true ? 'oui' : v === false ? 'non' : '';
const enBooleen = (v: string): boolean | null => (v ? v === 'oui' : null);

/** La saisie, vierge ou reprise de ce qui a déjà été répondu. */
export function saisieDepuis(lue?: ArriveeDeclaree | null): ArriveeEnSaisie {
	const biens = Object.fromEntries(
		NATURES.map((nature) => {
			const declares = (lue?.biens ?? []).filter((b) => b.nature === nature);
			const numeros = declares.map((b) => b.numero).filter(Boolean);
			return [nature, { coche: declares.length > 0, numero: numeros.join(', ') }];
		}),
	) as ArriveeEnSaisie['biens'];
	return {
		emmenage: enReponse(lue?.emmenage),
		achat: enReponse(lue?.achat),
		date: lue?.date_arrivee ?? '',
		ancien: lue?.ancien_coproprietaire ?? '',
		plusieurs: enReponse(lue?.achat_a_plusieurs),
		interphone: lue?.nom_interphone ?? '',
		enSociete: lue?.societe ? 'oui' : '',
		societe: lue?.societe ?? '',
		biens,
	};
}

/** La date et les biens se demandent à qui achète, et au locataire qui emménage. */
export const concerneUnBien = (saisie: ArriveeEnSaisie, statut: string | null | undefined) => {
	const q = questionsDe(statut);
	return q.achat ? saisie.achat === 'oui' : q.emmenage && saisie.emmenage === 'oui';
};

export const aRepondu = (s: ArriveeEnSaisie): boolean => !!(s.emmenage || s.achat || s.enSociete);

/** Plusieurs numéros dans un champ, séparés par une virgule : autant de biens. */
function biensSaisis(s: ArriveeEnSaisie): ArriveeSaisie['biens'] {
	return NATURES.filter((nature) => s.biens[nature].coche)
		.flatMap((nature) => {
			const numeros = s.biens[nature].numero
				.split(',')
				.map((n) => n.trim())
				.filter(Boolean);
			return (numeros.length ? numeros : [null]).map((numero) => ({ nature, numero }));
		})
		.slice(0, 10);
}

/** Ce qui part : les réponses aux questions posées, et rien de ce qu'une autre réponse a masqué. */
export function arriveeAEnvoyer(
	s: ArriveeEnSaisie,
	statut: string,
	{ avecSociete = true } = {},
): ArriveeSaisie {
	const q = questionsDe(statut);
	const achete = q.achat && s.achat === 'oui';
	const emmenage = q.emmenage && s.emmenage === 'oui';
	const bien = concerneUnBien(s, statut);
	return {
		emmenage: q.emmenage ? enBooleen(s.emmenage) : null,
		achat: q.achat ? enBooleen(s.achat) : null,
		date_arrivee: (bien && s.date) || null,
		ancien_coproprietaire: (achete && s.ancien.trim()) || null,
		achat_a_plusieurs: achete ? enBooleen(s.plusieurs) : null,
		nom_interphone: (emmenage && s.interphone.trim()) || null,
		biens: bien ? biensSaisis(s) : [],
		...(q.achat && avecSociete && s.enSociete
			? { societe: s.enSociete === 'oui' ? s.societe.trim() : '' }
			: {}),
	};
}

/** Les réponses, une ligne chacune. `avecVides` : le conseil lit aussi « non précisé ». */
export function lignesDeLArrivee(
	lue: ArriveeDeclaree,
	statut: string,
	t: Traduire,
	{ avecVides = false, avecSociete = true } = {},
): { libelle: string; valeur: string }[] {
	const q = questionsDe(statut);
	const ouiNon = (v: boolean | null) => (v === null ? '' : v ? t('Oui') : t('Non'));
	const bien = lue.achat || (statut === 'locataire' && lue.emmenage);
	const suite = !lue.traitee;
	const lignes: [boolean, string, string][] = [
		[q.emmenage, t('Emménagement récent'), ouiNon(lue.emmenage)],
		[q.achat, t('Achat récent'), ouiNon(lue.achat)],
		[
			!!bien && suite,
			q.achat ? t('Date de l’achat') : t('Début du bail'),
			lue.date_arrivee ? fmtDate(lue.date_arrivee) : '',
		],
		[
			!!lue.achat && suite && !lue.ancien_inutile,
			t('Ancien copropriétaire'),
			lue.ancien_coproprietaire ?? '',
		],
		[!!lue.achat && suite, t('Achat à plusieurs'), ouiNon(lue.achat_a_plusieurs)],
		[
			!!bien && suite,
			t('Biens concernés'),
			lue.biens.map((b) => [nomDuBien(b.nature, t), b.numero].filter(Boolean).join(' ')).join(', '),
		],
		[q.achat && avecSociete, t('Société propriétaire'), lue.societe ?? ''],
		[!!lue.emmenage && !!lue.nom_interphone, t('Nom pour l’interphone'), lue.nom_interphone ?? ''],
	];
	return lignes
		.filter(([posee, , valeur]) => posee && (valeur || avecVides))
		.map(([, libelle, valeur]) => ({ libelle, valeur: valeur || t('non précisé') }));
}
