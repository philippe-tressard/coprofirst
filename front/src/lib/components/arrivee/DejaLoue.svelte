<!--
  Ce que le conseil doit savoir avant de valider un locataire : le logement qu'il désigne a déjà
  quelqu'un (#4456). La liste est celle de « Deux locataires sur un même lot » (`SecondsLocataires`),
  où il répond ensuite : une seule lecture dit qui est là. Se tait quand le logement est libre.
-->
<script lang="ts">
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import { locataires, type SecondLocataire } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { onMount } from 'svelte';

	export let compteId: number;

	let cas: SecondLocataire[] = [];
	let erreur = '';

	$: noms = [...new Set(cas.map((c) => c.ancien.nom_affiche))].join(', ');
	$: lots = [...new Set(cas.flatMap((c) => c.lots))].join(', ');
	/**  Le serveur le dit : la carte ne devine pas ce que la validation donnera. */
	$: donne = cas.some((c) => c.rattache_a_la_validation);

	onMount(async () => {
		try {
			cas = (await locataires.seconds()).filter((c) => c.nouveau.ref === `compte:${compteId}`);
		} catch (e) {
			erreur = messageErreur(e, $t('Impossible de savoir si le logement est déjà loué.'));
		}
	});
</script>

{#if erreur}
	<p class="muted" role="status">{erreur}</p>
{:else if cas.length}
	<div class="deja-loue">
		<EncartAvertissement role="status">
			<strong>{$t('Logement déjà loué à {noms} ({lots}).', { noms, lots })}</strong>
			{#if !donne}
				<p>
					{$t(
						'Valider le compte ne lui donne pas le logement : répondez ensuite dans « Deux locataires sur un même lot ».',
					)}
				</p>
			{/if}
		</EncartAvertissement>
	</div>
{/if}

<style>
	.deja-loue {
		margin-bottom: 0.75rem;
	}
	.deja-loue p {
		margin: 0.25rem 0 0;
	}
</style>
