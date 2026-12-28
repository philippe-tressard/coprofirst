/**
 * Après une réinitialisation du mot de passe, la personne dit ce qui ouvre encore son compte :
 * ses passkeys, ses comptes Google et Apple (`api/app/auth/moyens_d_entree.py`). L'API sert
 * `moyens_a_revoir` ; elle ne ferme rien, et la question se remet à la connexion suivante.
 */
import { menerAuPassage } from '#lib/passage-oblige.ts';

export const CHEMIN_MOYENS_D_ENTREE = '/auth/moyens-d-entree';

/** Mène à la question, en gardant la destination. */
export const menerAuxMoyensDEntree = (): void => menerAuPassage(CHEMIN_MOYENS_D_ENTREE);
