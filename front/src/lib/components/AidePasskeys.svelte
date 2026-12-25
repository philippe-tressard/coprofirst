<!--
  « Comment ça marche ? » — l'aide des passkeys pour qui n'en a jamais créé (#4059).

  Elle dit ce que la fenêtre de l'appareil ne dit pas : où la passkey se range, si elle
  marche ailleurs, comment entrer ensuite, et quoi faire d'un ajout interrompu ou d'un
  appareil perdu. Repliée :
  au Profil comme sur l'écran obligatoire, le geste d'ajout reste ce qu'on voit d'abord.

  L'administrateur dont la passkey est exigée n'entre pas avec son mot de passe seul
  (`api/app/auth/passkey_admin.py`) : sa réponse à l'appareil perdu est une autre passkey,
  sinon le lien de secours, que la connexion offre APRÈS le mot de passe saisi.

  Les boutons cités portent leur clé (`{bouton}`) : l'aide suit leur libellé et leur langue.
-->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';

	/** Le compte doit présenter sa passkey à chaque connexion (`passkey_exigee`). */
	export let exigee: boolean;

	$: reponses = [
		{
			question: $t('Où est-elle rangée ?'),
			reponse: $t(
				'Dans le gestionnaire de mots de passe de votre appareil : celui d’Apple, de Google, de Windows, ou un autre que vous avez installé. À l’ajout, une fenêtre de l’appareil vous propose lequel : prenez celui que vous utilisez déjà.',
			),
		},
		{
			question: $t('Marche-t-elle sur mes autres appareils ?'),
			reponse: $t(
				'Oui, si ce gestionnaire se synchronise avec eux. Sinon, un ordinateur peut afficher à la connexion un QR code à scanner avec votre téléphone ; vous pouvez ensuite y ajouter une autre passkey.',
			),
		},
		{
			question: $t('Comment me connecter ensuite ?'),
			reponse: $t(
				'Sur la page de connexion, choisissez « {bouton} » : vous n’avez ni adresse ni mot de passe à saisir.',
				{ bouton: $t('Se connecter avec une passkey') },
			),
		},
		{
			question: $t('L’ajout s’est interrompu ?'),
			reponse: $t(
				'Si la passkey n’est pas dans la liste de cet écran, le site ne la connaît pas : elle ne vous connectera pas, même si votre appareil la propose. Recommencez l’ajout.',
			),
		},
		{
			question: $t('Et si je perds un appareil ?'),
			reponse: exigee
				? $t(
						'Connectez-vous avec une autre passkey et retirez ici celle de l’appareil perdu. Si vous n’en avez pas d’autre, saisissez votre adresse et votre mot de passe sur la page de connexion, puis choisissez « {bouton} » : le lien reçu par courriel retire toutes vos passkeys, et vous en créez une nouvelle.',
						{ bouton: $t('J’ai perdu l’appareil de ma passkey') },
					)
				: $t(
						'Connectez-vous avec votre mot de passe, puis retirez ici la passkey de cet appareil : elle ne vous connectera plus, d’aucun appareil.',
					),
		},
	];
</script>

<details class="aide-passkeys">
	<summary class="aide-passkeys-titre">{$t('Comment ça marche ?')}</summary>
	<dl class="aide-passkeys-corps">
		{#each reponses as { question, reponse } (question)}
			<dt>{question}</dt>
			<dd>{reponse}</dd>
		{/each}
	</dl>
</details>

<style>
	.aide-passkeys {
		margin-top: 0.35rem;
	}
	.aide-passkeys-titre {
		width: fit-content;
		padding: 0.35rem 0;
		cursor: pointer;
		font-size: var(--fs-md);
		color: var(--color-text-muted);
	}
	@media (hover: hover) and (pointer: fine) {
		.aide-passkeys-titre:hover {
			color: var(--color-text);
		}
	}
	/*  Cible tactile (socle 11 §10) : la ligne entière, au pouce. */
	@media (max-width: 480px) {
		.aide-passkeys-titre {
			width: auto;
			min-height: 44px;
			padding: 0.85rem 0;
		}
	}
	.aide-passkeys-corps {
		max-width: 65ch;
		margin: 0.25rem 0 0.75rem;
		font-size: var(--fs-md);
		line-height: 1.5;
	}
	.aide-passkeys-corps dt {
		font-weight: 600;
	}
	.aide-passkeys-corps dd {
		margin: 0 0 0.6rem;
		color: var(--color-text-muted);
	}
</style>
