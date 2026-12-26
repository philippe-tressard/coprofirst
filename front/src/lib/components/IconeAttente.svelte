<!--
  IconeAttente.svelte — l'icône d'un geste qui PREND DU TEMPS : la sienne au
  repos (le contenu du composant), ⏳ qui clignote tant qu'il travaille.

  ## Pourquoi (26/12/2026, #4099, demandé par l'utilisateur)

  > « le bouton de génération de PDF (nouvel arrivant, fiches, manuel…), le faire
  >   clignoter comme pour l'IA pour dire à l'utilisateur qu'il est en préparation »

  Le sablier vivait dans `IconeIA` (17/10/2026). Un PDF se compose en une à vingt
  secondes : la même attente, donc le même dessin — il est ici, une fois. `IconeIA`
  l'emploie et n'y ajoute que sa marque, ✨ ; les PDF, par `#lib/ouverture-pdf`.

  ## Ce qu'il porte, et ce qu'il laisse au bouton

  - `hourglass` au trait (`IconeAction`), en Bleu Seine : gris, un sablier de 16 px
    ne se remarquait pas ;
  - le **clignotement**, immobile sous `prefers-reduced-motion` : le sablier reste,
    coloré.

  Le bouton ou le lien garde son libellé, son refus du second clic et
  `aria-busy={enCours}` : le sablier se voit, l'attente doit aussi s'ENTENDRE
  (`npm run lint:geste-ia`, `npm run lint:attente-pdf`).
-->
<script lang="ts">
	import IconeAction from '#lib/components/IconeAction.svelte';

	/** Vrai pendant le travail : l'icône du repos laisse la place à ⏳. */
	export let enCours: boolean;
</script>

{#if enCours}
	<span class="icone-attente"><IconeAction icone="hourglass" /></span>
{:else}
	<slot />
{/if}

<style>
	.icone-attente {
		display: inline-flex;
		/*  Au fil d'un texte (le « en PDF » de la FAQ) ; sans effet dans un bouton. */
		vertical-align: -0.15em;
		/*  L'attente se voit : un mouvement sans fin qui dit « ça travaille »
		    (`lint:animations-infinies`, ATTENTES). */
		animation: clignote-attente 1s ease-in-out infinite;
	}
	/*  Le sablier prend la couleur de l'action, même sur un bouton désactivé : il
	    dit que le clic A été pris, pas que le bouton est indisponible. */
	.icone-attente :global(.icone-action) {
		color: var(--color-primary);
	}
	/*  Dans un bouton qui PARLE (`.btn`), la couleur de son texte : le Bleu Seine
	    disparaîtrait sur `.btn-primary`. */
	:global(.btn) .icone-attente :global(.icone-action) {
		color: inherit;
	}
	@keyframes clignote-attente {
		0%,
		100% {
			opacity: 1;
		}
		50% {
			opacity: 0.2;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.icone-attente {
			animation: none;
		}
	}
</style>
