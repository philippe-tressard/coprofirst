/**
 * **L'accord à la mesure d'audience** (#4226) — la règle vit dans l'API
 * (`utils/telemetrie_compte`) ; ici, ce que le navigateur en fait.
 *
 * Oui : les pages vues portent le compte. Non : plus rien ne part. Pas encore répondu
 * (`telemetrie_a_demander`) : elles partent, et le serveur les compte sans le compte.
 */
import { auth as authApi, questionMesure, type User } from '#lib/api/index.ts';
import { setUser } from '#lib/stores/auth.ts';
import { setTelemetryOptOut } from '#lib/telemetry.ts';

type Compte = Pick<User, 'opt_out_telemetrie' | 'telemetrie_a_demander'>;

/** La réponse enregistrée, ou `null` tant qu'il n'y en a pas. */
export function reponseMesure(compte: Compte | null): 'oui' | 'non' | null {
	if (!compte || compte.telemetrie_a_demander) return null;
	return compte.opt_out_telemetrie ? 'non' : 'oui';
}

/**
 * Enregistre la réponse. L'envoi se coupe AVANT, et la file se vide : une page vue sans
 * accord partirait sinon après un « Oui », et porterait le compte.
 */
export async function repondreMesure(compte: Compte | null, accepte: boolean): Promise<void> {
	setTelemetryOptOut(true);
	try {
		await authApi.toggleOptOutTelemetrie({ opt_out_telemetrie: !accepte });
	} catch (e) {
		setTelemetryOptOut(reponseMesure(compte) === 'non');
		throw e;
	}
	setTelemetryOptOut(!accepte);
	setUser(await authApi.me());
}

/**
 * Ferme la question sans y répondre : le serveur ne la reposera plus (#4255). Un échec ne se
 * dit pas à qui vient de fermer une fenêtre — elle lui reviendrait simplement une autre fois.
 */
export function fermerQuestionMesure(): void {
	questionMesure.fermer().catch((e) => console.warn('Question non fermée', e));
}
