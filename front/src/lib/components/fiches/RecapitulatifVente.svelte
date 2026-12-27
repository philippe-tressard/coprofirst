<!--
  Ce que la vente va faire (#4129), en phrases écrites par le serveur : ce qui l'empêche, ce
  qui change, ce qui reste, les badges à récupérer et qui sera prévenu.
-->
<script lang="ts">
	import type { ApercuVente } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';

	export let apercu: ApercuVente;

	$: blocs = [
		{ titre: $t('Ce qui change'), phrases: apercu.changements },
		{ titre: $t('À savoir'), phrases: apercu.avertissements },
		{ titre: $t('Ce qui ne change pas'), phrases: apercu.inchange },
		{ titre: $t('À récupérer'), phrases: apercu.a_reprendre },
		{ titre: $t('Prévenus par courriel et dans l’application'), phrases: apercu.prevenus },
	].filter((b) => b.phrases.length);
</script>

{#if apercu.blocages.length}
	<div class="alert alert-error" role="alert">
		{#each apercu.blocages as phrase (phrase)}<div>{phrase}</div>{/each}
	</div>
{/if}
{#each blocs as bloc (bloc.titre)}
	<h5>{bloc.titre}</h5>
	<ul>
		{#each bloc.phrases as phrase, i (i)}<li>{phrase}</li>{/each}
	</ul>
{/each}

<style>
	h5 {
		margin: 0.75rem 0 0.25rem;
		font-size: var(--fs-base);
		font-weight: 600;
	}
	ul {
		margin: 0;
		padding-left: 1.2rem;
	}
	li {
		margin: 0.15rem 0;
	}
</style>
