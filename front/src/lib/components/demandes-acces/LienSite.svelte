<!--
  Ouvrir le site où le badge se programme (#4370), quand son adresse est réglée dans Admin › Badges
  et télécommandes. Le serveur ne sert qu'une adresse http(s) : le reste est un simple nom.
-->
<script lang="ts">
	import type { DemandeDetail } from '#lib/api/index.ts';
	import Icon from '#lib/components/Icon.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let demande: DemandeDetail;
</script>

{#if demande.site_url}
	<div class="lien">
		<a
			class="btn btn-outline btn-sm"
			href={demande.site_url}
			target="_blank"
			rel="noopener noreferrer"
		>
			{$t('Ouvrir {site}', { site: demande.site })}
			<Icon name="external-link" size={14} />
		</a>
	</div>
{/if}

<style>
	.lien {
		margin: 0.6rem 0;
	}
</style>
