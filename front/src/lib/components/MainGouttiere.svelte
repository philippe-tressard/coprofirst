<!--
  MainGouttiere.svelte — QUI A LA MAIN sur un dossier, au pied de sa gouttière.

  ## Pourquoi (25/12/2026, maquette B, choisie parmi trois)

  « Celui qui a la main, dans la gouttière, en dernier et en plus petit » : CS, AG,
  Syndic, Prestataire, ou l'état final. C'est l'ÉTAT du dossier, déplacé — la
  dernière ligne ne le répète plus, elle nomme le ou les prestataires
  (`PastillesAffaire`). Un nom d'entreprise n'aurait pas tenu dans les cinq rem.

  🔴 Le mot est SERVI (`a_la_main`, `api/app/utils/qui_a_la_main`), jamais composé
  ici : le Fil, Dossiers et les apps lisent le même. Une actualité sans suivi n'est
  chez personne : rien n'est rendu. La teinte, et « Fusionné », sont ceux du badge
  d'état (`BadgeEtatAffaire`) : l'état garde une seule écriture.

  Rendu en DERNIER dans le créneau `gouttiere` de `CarteListe`, en bande collée au
  bas de la colonne. Au téléphone la gouttière est une ligne : une capsule au bout.
-->
<script lang="ts">
	import BadgeEtatAffaire from './BadgeEtatAffaire.svelte';
	import type { Ticket } from '#lib/api/index.ts';
	import { etatAffiche, libelleEtatAffiche } from '#lib/suivi-actualite.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Le dossier — absent au Fil sur une carte qui n'en est pas un. */
	export let affaire: Ticket | null | undefined = null;
</script>

{#if affaire?.a_la_main}
	<!--  Le survol dit l'état en entier (« Chez le syndic »), servi lui aussi — sauf
	      absorbée, où l'état reçu est celui de sa principale. -->
	<span class="main-gouttiere" title={affaire.fusionnee ? undefined : libelleEtatAffiche(affaire)}>
		<span class="sr-only">{$t('État :')} </span>
		<BadgeEtatAffaire
			statut={etatAffiche(affaire)}
			libelle={affaire.a_la_main}
			fusionnee={affaire.fusionnee}
			compact
		/>
	</span>
{/if}

<style>
	/*  Une BANDE au pied : elle reprend le retrait de la colonne (`--g-retrait-*`,
	    `Gouttiere`) pour en toucher les bords, et `auto` la pousse en bas d'une
	    carte haute. Le texte passe à la ligne plutôt que de se couper : l'anglais
	    est plus long (« Managing agent »). */
	.main-gouttiere {
		position: relative;
		align-self: stretch;
		margin: auto calc(-1 * var(--g-retrait-x)) calc(-1 * var(--g-retrait-y));
		line-height: 1.35;
	}
	.main-gouttiere :global(.badge) {
		display: block;
		padding: 0.2rem 0.3rem;
		border-radius: 0 0 0 calc(var(--radius) - 1px);
	}

	@media (max-width: 480px) {
		.main-gouttiere {
			align-self: center;
			margin: 0;
		}
		.main-gouttiere :global(.badge) {
			padding: 0.1rem 0.4rem;
			border-radius: 0.375rem;
			white-space: nowrap;
		}
	}
</style>
