/**
 * Les passkeys côté navigateur (#3775) : ce que l'appareil sait faire, et les deux
 * gestes — en créer une, en présenter une.
 *
 * Le serveur parle JSON (`api/app/auth/passkeys.py`) et le navigateur des tampons
 * d'octets. La conversion est celle du navigateur quand il la porte
 * (`parseCreationOptionsFromJSON`, `toJSON`), écrite ici sinon : un Safari d'avant 2025
 * et les extensions de gestionnaires de mots de passe ne l'ont pas tous. Aucune
 * dépendance npm : l'API est celle du navigateur.
 *
 * Rien ici ne décide QUI peut entrer : l'appareil signe le défi, le serveur vérifie.
 */
import { get } from 'svelte/store';
import { t as traduction } from '#lib/i18n/index.ts';

/** Les options que le serveur rend, telles quelles (`PublicKeyCredential…OptionsJSON`). */
export type OptionsPasskey = Record<string, unknown>;
/** La réponse de l'appareil, en JSON : ce que le serveur attend dans `reponse`. */
export type ReponsePasskey = Record<string, unknown>;

/** La personne ferme la fenêtre, ou le délai passe : ni panne ni erreur de saisie. */
export class PasskeyAnnulee extends Error {}
/** L'appareil porte déjà une passkey de ce compte (`InvalidStateError`). */
export class PasskeyDejaPresente extends Error {}
/** Le navigateur refuse le geste ICI — le plus souvent, le site est ouvert à une autre
 *  adresse que celle de l'installation (`SecurityError`). */
export class PasskeyImpossible extends Error {}

/**
 * La phrase d'un geste d'appareil manqué — `null` quand l'erreur vient d'ailleurs
 * (réseau, refus du serveur : `messageErreur`). Lue à l'échec, jamais au rendu.
 */
export function messageAppareil(e: unknown): string | null {
	const t = get(traduction);
	if (e instanceof PasskeyAnnulee)
		return t('Le geste a été annulé sur l’appareil : aucune passkey n’a été utilisée.');
	if (e instanceof PasskeyDejaPresente)
		return t('Cet appareil porte déjà une passkey de ce compte.');
	if (e instanceof PasskeyImpossible)
		return t(
			'Ce navigateur refuse les passkeys à cette adresse : ouvrez le site à son adresse habituelle.',
		);
	return null;
}

/** Le navigateur propose-t-il les passkeys ICI ? Faux hors HTTPS (sauf `localhost`). */
export function passkeysDisponibles(): boolean {
	return (
		typeof window !== 'undefined' &&
		window.isSecureContext &&
		typeof window.PublicKeyCredential === 'function' &&
		typeof navigator.credentials?.create === 'function'
	);
}

function octets(texte: string): ArrayBuffer {
	const base64 = texte.replace(/-/g, '+').replace(/_/g, '/');
	const binaire = atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, '='));
	const tampon = new Uint8Array(binaire.length);
	for (let i = 0; i < binaire.length; i++) tampon[i] = binaire.charCodeAt(i);
	return tampon.buffer;
}

function enBase64url(tampon: ArrayBuffer | null | undefined): string | undefined {
	if (!tampon) return undefined;
	let binaire = '';
	for (const octet of new Uint8Array(tampon)) binaire += String.fromCharCode(octet);
	return btoa(binaire).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

type Designee = { id: string } & Record<string, unknown>;

const avecIdentifiants = (liste: unknown) =>
	((liste as Designee[] | undefined) ?? []).map((c) => ({ ...c, id: octets(c.id) }));

function optionsDeCreation(json: OptionsPasskey): PublicKeyCredentialCreationOptions {
	const natif = window.PublicKeyCredential as typeof PublicKeyCredential & {
		parseCreationOptionsFromJSON?: (o: unknown) => PublicKeyCredentialCreationOptions;
	};
	if (natif.parseCreationOptionsFromJSON) return natif.parseCreationOptionsFromJSON(json);
	const compte = json.user as Designee;
	return {
		...json,
		challenge: octets(json.challenge as string),
		user: { ...compte, id: octets(compte.id) },
		excludeCredentials: avecIdentifiants(json.excludeCredentials),
	} as unknown as PublicKeyCredentialCreationOptions;
}

function optionsDePresentation(json: OptionsPasskey): PublicKeyCredentialRequestOptions {
	const natif = window.PublicKeyCredential as typeof PublicKeyCredential & {
		parseRequestOptionsFromJSON?: (o: unknown) => PublicKeyCredentialRequestOptions;
	};
	if (natif.parseRequestOptionsFromJSON) return natif.parseRequestOptionsFromJSON(json);
	return {
		...json,
		challenge: octets(json.challenge as string),
		allowCredentials: avecIdentifiants(json.allowCredentials),
	} as unknown as PublicKeyCredentialRequestOptions;
}

/** La réponse de l'appareil en JSON — par `toJSON()` s'il existe, champ par champ sinon. */
function enJson(reponse: PublicKeyCredential): ReponsePasskey {
	//  `toJSON` est typée présente ; un gestionnaire de mots de passe en extension rend
	//  parfois un objet qui ne la porte pas.
	const native = reponse as Omit<PublicKeyCredential, 'toJSON'> & { toJSON?: () => unknown };
	if (typeof native.toJSON === 'function') return native.toJSON() as ReponsePasskey;
	const r = reponse.response as AuthenticatorResponse &
		Partial<AuthenticatorAttestationResponse> &
		Partial<AuthenticatorAssertionResponse>;
	return {
		id: reponse.id,
		rawId: enBase64url(reponse.rawId),
		type: reponse.type,
		authenticatorAttachment: reponse.authenticatorAttachment ?? undefined,
		clientExtensionResults: reponse.getClientExtensionResults?.() ?? {},
		response: {
			clientDataJSON: enBase64url(r.clientDataJSON),
			attestationObject: enBase64url(r.attestationObject),
			transports: r.getTransports?.(),
			authenticatorData: enBase64url(r.authenticatorData),
			signature: enBase64url(r.signature),
			userHandle: enBase64url(r.userHandle),
		},
	};
}

/** Le geste de l'appareil ; un refus ou une fenêtre fermée devient `PasskeyAnnulee`. */
async function demander(geste: () => Promise<Credential | null>): Promise<ReponsePasskey> {
	let reponse: Credential | null;
	try {
		reponse = await geste();
	} catch (e) {
		if (!(e instanceof DOMException)) throw e;
		//  `NotAllowedError` : refus, fenêtre fermée ou délai passé — le navigateur ne dit pas
		//  lequel, exprès. Tout autre refus (`SecurityError` : domaine qui n'est pas celui du
		//  site) se DIT : un bouton qui ne fait rien laisse chercher.
		if (e.name === 'NotAllowedError' || e.name === 'AbortError') throw new PasskeyAnnulee(e.name);
		if (e.name === 'InvalidStateError') throw new PasskeyDejaPresente(e.name);
		throw new PasskeyImpossible(e.name);
	}
	if (!reponse) throw new PasskeyAnnulee('aucune');
	return enJson(reponse as PublicKeyCredential);
}

/** Crée une passkey sur cet appareil pour les options reçues du serveur. */
export const creerPasskey = (options: OptionsPasskey): Promise<ReponsePasskey> =>
	demander(() => navigator.credentials.create({ publicKey: optionsDeCreation(options) }));

/** Présente une passkey de cet appareil au défi reçu du serveur. */
export const presenterPasskey = (options: OptionsPasskey): Promise<ReponsePasskey> =>
	demander(() => navigator.credentials.get({ publicKey: optionsDePresentation(options) }));
