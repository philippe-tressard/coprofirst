/**
 * Les refus de l'API qu'un écran RECONNAÎT, par leur code (#3300).
 *
 * Depuis #3297, un refus est servi `{detail, code}` : la phrase suit la langue du compte,
 * le code ne bouge pas. Reconnaître un refus à sa phrase (« rifier votre adresse ») ne tenait
 * qu'aussi longtemps que les deux langues partageaient un mot. Un code se compare à
 * `ApiError.code`, et ne s'écrit qu'ici.
 *
 * 🔒 `npm run lint:catalogue` refuse un code absent du catalogue des messages de l'API
 * (`api/app/utils/messages_api.json`) : un renommage côté serveur casse la CI, pas l'écran.
 */
export const REFUS = {
	/** La connexion d'un compte dont l'adresse n'est pas vérifiée (`routers/auth`). */
	adresseNonVerifiee: 'veuillez_verifier_votre_adresse_e_mail_consultez_votre',
	/** Le mot de passe seul d'un administrateur qui entre par sa passkey (`auth/passkey_admin`). */
	passkeyExigee: 'passkey_exigee_a_la_connexion',
	/** L'identité Google ou Apple prouvée ne vaut plus pour s'inscrire (`auth/identites_externes`). */
	inscriptionEchue: 'connexion_externe_inscription_echue',
	/** Les lots proposés pour un nom ou une société ont changé depuis leur lecture (#4297). */
	lotsDuNomPerimes: 'ces_lots_ne_sont_plus_proposes_pour_ce_nom_relisez_les',
	lotsSocietePerimes: 'ces_lots_ne_sont_plus_proposes_pour_cette_societe_relisez_les',
} as const;
