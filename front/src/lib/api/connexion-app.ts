//  Se connecter à l'app par le navigateur (#3905) — `routers/auth_app.py`. La page du site
//  n'appelle que ces deux routes ; la troisième, l'échange du code, est à l'app.
import { api } from './client';
import type { OptionsPasskey, ReponsePasskey } from '#lib/passkeys.ts';

export interface CodeRemis {
	code: string;
	/**  L'adresse de la copropriété : l'app refuse un code qui ne vient pas d'elle. */
	emetteur: string;
	/**  Où rendre la main à l'app — servie, jamais lue dans l'adresse de la page. */
	retour: string;
}

export const connexionApp = {
	defi: (code_challenge: string) => api.post<OptionsPasskey>('/auth/app/defi', { code_challenge }),
	code: (reponse: ReponsePasskey) => api.post<CodeRemis>('/auth/app/code', { reponse }),
};
