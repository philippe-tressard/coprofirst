/**
 * Un compte au mot de passe TEMPORAIRE ne fait que le changer (#3019).
 *
 * Les deux comptes initiaux d'une installation neuve naissent avec un mot de passe
 * écrit au journal du conteneur. L'API sert `mot_de_passe_a_changer` sur le compte
 * (`GET /auth/me`, la connexion) et refuse tout le reste — 403,
 * `detail.code === MOTIF_MOT_DE_PASSE_A_CHANGER` — sauf lire son profil et changer
 * son mot de passe (`api/app/auth/mot_de_passe_a_changer.py`).
 *
 * L'écran suit le CHAMP, et le refus y mène aussi : `#lib/passage-oblige`, la forme
 * commune avec la passkey de l'administrateur (#3775).
 *
 * Le motif est une copie de celui de l'API — front et API ne partagent aucun
 * fichier (#335) : 🔒 `api/tests/test_mot_de_passe_a_changer.py` les compare.
 */

import { estRefusDeMotif, menerAuPassage } from '#lib/passage-oblige.ts';

export const MOTIF_MOT_DE_PASSE_A_CHANGER = 'mot_de_passe_a_changer';

/** L'écran du changement — hors du squelette `(app)`, qui charge ce que l'API refuse. */
export const CHEMIN_MOT_DE_PASSE_TEMPORAIRE = '/auth/mot-de-passe-temporaire';

/** Ce `detail` d'une réponse en erreur est-il le refus du mot de passe temporaire ? */
export const estRefusMotDePasseTemporaire = (detail: unknown): boolean =>
	estRefusDeMotif(detail, MOTIF_MOT_DE_PASSE_A_CHANGER);

/** Mène au changement, en gardant la destination (`#lib/passage-oblige`). */
export const menerAuChangement = (): void => menerAuPassage(CHEMIN_MOT_DE_PASSE_TEMPORAIRE);
