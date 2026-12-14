<!--
  La VÉRIFICATION d'un usage de l'assistant IA : un bouton qui pose une vraie
  question au modèle de CET usage, et le verdict (#984, 17/09/2026).

  Sorti de `BlocUsageIA` le 10/12/2026 (#3301) : le bloc franchissait 500 lignes
  en recevant sa traduction (modularité, rang 1) — comme `CoutUsageIA` avant lui.
  Le test porte sur la configuration ENREGISTRÉE : il ne lit rien du bloc, que le
  code de l'usage et la présence d'une clé.
-->
<script lang="ts">
	import SectionFormulaire from '#lib/components/SectionFormulaire.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { config as configApi } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Le code de l'usage testé (`UsageIA.code`). */
	export let code: string;
	/** Une clé est-elle enregistrée ? Sans elle, pas de test. */
	export let clePosee = false;

	let test: { etat: 'aucun' | 'encours' | 'ok' | 'ko'; message: string } = {
		etat: 'aucun',
		message: '',
	};

	async function tester() {
		test = { etat: 'encours', message: '' };
		try {
			const r = await configApi.llmTest(code);
			test = {
				etat: 'ok',
				message: $t('{fournisseur} · {modele} — réponse « {reponse} » en {duree} ms', {
					fournisseur: r.fournisseur,
					modele: r.modele,
					reponse: r.reponse,
					duree: r.duree_ms,
				}),
			};
		} catch (e) {
			test = { etat: 'ko', message: messageErreur(e, $t('Le test a échoué')) };
		}
	}
</script>

<SectionFormulaire titre={$t('Vérification')}>
	<p class="aide explication-test">
		<PhraseBalisee
			phrase={$t('Ce test pose une vraie question au modèle de {usage} et attend sa réponse.')}
			gras={{ usage: $t('cet usage') }}
		/>
		⚠️ <PhraseBalisee
			phrase={$t(
				'Il porte sur la configuration {enregistree} : cliquez d’abord sur « Enregistrer » si vous venez de modifier un champ. L’usage n’a pas besoin d’être activé.',
			)}
			gras={{ enregistree: $t('enregistrée') }}
		/>
	</p>
	<div class="ligne-test">
		<button
			class="btn btn-outline"
			type="button"
			on:click={tester}
			disabled={test.etat === 'encours' || !clePosee}
		>
			{test.etat === 'encours' ? $t('Test en cours…') : $t('🔌 Tester la connexion')}
		</button>
		{#if test.etat === 'ok'}
			<span class="verdict ok">✅ {test.message}</span>
		{:else if test.etat === 'ko'}
			<span class="verdict ko">⚠️ {test.message}</span>
		{/if}
	</div>
</SectionFormulaire>

<style>
	.ligne-test {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		flex-wrap: wrap;
	}
	.verdict {
		font-size: var(--fs-base);
	}
	.verdict.ok {
		color: var(--color-success);
	}
	.verdict.ko {
		color: var(--color-danger);
	}
	.explication-test {
		margin-bottom: 0.6rem;
	}
</style>
