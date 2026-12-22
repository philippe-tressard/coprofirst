/**
 * L'administrateur inscrit après le lot 1b enregistre sa passkey avant tout autre geste
 * (#3775). L'API sert `passkey_a_enregistrer` sur le compte et refuse le reste — 403,
 * `detail.code === MOTIF_PASSKEY_A_ENREGISTRER` — sauf lire son profil, changer un mot de
 * passe temporaire et enregistrer la passkey (`api/app/auth/passkey_admin.py`).
 *
 * Même forme que le mot de passe temporaire : `#lib/passage-oblige`. Le motif est une copie
 * de celui de l'API, publiée aux apps (`constantes-clients.json`, `motifPasskeyAEnregistrer`).
 */
import { estRefusDeMotif, menerAuPassage } from '#lib/passage-oblige.ts';

export const MOTIF_PASSKEY_A_ENREGISTRER = 'passkey_a_enregistrer';

/** L'écran de l'enregistrement — hors du squelette `(app)`, qui charge ce que l'API refuse. */
export const CHEMIN_PASSKEY_OBLIGATOIRE = '/auth/passkey-obligatoire';

export const estRefusPasskeyAEnregistrer = (detail: unknown): boolean =>
	estRefusDeMotif(detail, MOTIF_PASSKEY_A_ENREGISTRER);

/** Mène à l'enregistrement, en gardant la destination. */
export const menerALaPasskey = (): void => menerAuPassage(CHEMIN_PASSKEY_OBLIGATOIRE);
