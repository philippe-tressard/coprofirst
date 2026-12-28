/**
 * Ce qui suit une session ouverte — par mot de passe, passkey, Google ou Apple : un seul
 * chemin, écrit une fois (#3775). Il vivait dans l'écran de connexion tant qu'il y était seul.
 */
import { goto } from '$app/navigation';
import type { User } from '#lib/api/types.ts';
import { menerAuChangement } from '#lib/mot-de-passe-temporaire.ts';
import { menerAuxMoyensDEntree } from '#lib/moyens-d-entree.ts';
import { menerALaPasskey } from '#lib/passkey-obligatoire.ts';
import { destinationApresConnexion } from '#lib/redirection.ts';
import { setUser } from '#lib/stores/auth.ts';

export function entrer(user: User): void {
	setUser(user);
	//  Un mot de passe temporaire (#3019) se change avant d'entrer.
	if (user.mot_de_passe_a_changer) menerAuChangement();
	//  L'administrateur inscrit après le lot 1b enregistre d'abord sa passkey (#3775).
	else if (user.passkey_a_enregistrer) menerALaPasskey();
	//  Son mot de passe réinitialisé, il dit ce qui ouvre encore son compte.
	else if (user.moyens_a_revoir) menerAuxMoyensDEntree();
	else goto(destinationApresConnexion());
}
