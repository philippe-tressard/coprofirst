<!--
  BandeauRegistre.svelte — le bandeau d'un registre, en tête d'un écran :
  « 🔴 Urgence » (ce qui brûle) ou « 📌 Épinglé » (ce qu'il ne faut pas perdre de vue).

  ## Pourquoi un composant (18/12/2026, arbitrage n° 94, #3713)

  Le bandeau « Épinglé » vivait dans la page d'accueil seule. Signalé à l'écran sur
  la liste Dossiers : « on ne comprend pas que ces 2 affaires sont épinglées » — la
  liste les tenait en tête sans le dire. Le même objet se lit pareil sur ses deux
  rendus (arbitrage n° 93) : la liste prend donc le bandeau de l'accueil.

  ## Pourquoi il sert aussi les urgences (29/12/2026, arbitrage n° 129, #4331)

  L'urgence avait son propre rendu (`UrgencesAccueil`) : un cadre sans date, sans
  classement, sans pastilles ni auteur, sous un dossier épinglé qui les disait tous.
  Elle prend la carte du fil (`FluxCard`) ; ne reste au bandeau que ce qui distingue
  les registres — l'intitulé et la teinte.

  L'épinglé est volontairement CALME (gris et bleu de la charte) : il se distingue
  de la liste sans entrer en concurrence avec l'urgence, seule en rouge.
-->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';

	export let registre: 'urgent' | 'epingle';
</script>

<section
	class="bandeau-registre"
	class:bandeau-urgent={registre === 'urgent'}
	aria-labelledby="titre-{registre}"
>
	<h2 class="bandeau-titre" id="titre-{registre}">
		{#if registre === 'urgent'}🔴 {$t('Urgence')}{:else}📌 {$t('Épinglé')}{/if}
	</h2>
	<slot />
</section>

<style>
	.bandeau-registre {
		background: var(--color-bg);
		border: 1px solid var(--color-border);
		border-left: 4px solid var(--color-primary);
		border-radius: var(--radius);
		padding: 0.75rem 1rem 1rem;
		margin-bottom: 1rem;
	}
	.bandeau-titre {
		font-size: var(--fs-2xs);
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.06em;
		color: var(--color-text-muted);
		margin: 0 0 0.25rem;
	}
	.bandeau-urgent {
		background: var(--color-danger-fond);
		border-color: var(--color-danger);
	}
	.bandeau-urgent .bandeau-titre {
		color: var(--color-danger);
	}
</style>
