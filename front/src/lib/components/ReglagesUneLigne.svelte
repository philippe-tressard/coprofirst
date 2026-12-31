<!--
  ReglagesUneLigne.svelte — les réglages d'une liste qui n'a qu'UNE rangée de
  pastilles : la rangée et la recherche sur la même ligne.

  ## Pourquoi (#4429, 31/12/2026, arbitrage n° 139)

  Demandé à l'écran sur le fil d'activité : « ajouter une recherche sur les 2/3 de
  l'espace vide en conservant la ligne ». `ReglagesListe` met la recherche en tête
  et les filtres dessous : c'est la règle dès qu'il y a deux rangées. Avec une
  seule, la ligne a la place des deux.

  - bureau : les pastilles à gauche, le champ calé sur le bord droit des cartes ;
    l'aide « Cherche dans » ne paraît que lorsqu'on est dans le champ, posée
    par-dessus — la liste ne bouge pas, donc le clic sur un résultat tombe juste ;
  - téléphone : une loupe au bout des pastilles ouvre le champ à leur place, ✕ le
    vide et les ramène ;
  - `seule` (aucune rangée à montrer) : le champ occupe la ligne, libellé devant.

  Il ne cherche ni ne filtre : la saisie est liée, la rangée est le slot. La grille
  est celle de `ReglagesListe`, le champ `ChampRecherche`.
-->
<script lang="ts">
	import { tick } from 'svelte';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { t } from '#lib/i18n/index.ts';

	/** Unique sur la page (`ChampRecherche`). */
	export let id: string;
	export let recherche = '';
	export let placeholder = '';
	/** Ce que la recherche fouille — l'aide le dit. */
	export let dans: string;
	/** Aucune rangée de pastilles : le champ est seul sur la ligne. */
	export let seule = false;

	let ouverte = false;
	let champ: ChampRecherche;

	async function basculer() {
		ouverte = !ouverte;
		if (!ouverte) {
			recherche = '';
			return;
		}
		await tick();
		champ.focaliser();
	}
</script>

{#if seule}
	<ReglagesListe>
		<ChampRecherche {id} bind:valeur={recherche} {placeholder} {dans} aideAuFocus />
	</ReglagesListe>
{:else}
	<ReglagesListe uneLigne rechercheOuverte={ouverte}>
		<slot />
		<ChampRecherche
			bind:this={champ}
			{id}
			bind:valeur={recherche}
			{placeholder}
			{dans}
			aideAuFocus
			libelleMasque
		/>
		<button
			type="button"
			class="bascule-recherche"
			aria-expanded={ouverte}
			aria-controls={id}
			aria-label={ouverte ? $t('Fermer la recherche') : $t('Rechercher')}
			on:click={basculer}
		>
			<Icon name={ouverte ? 'x' : 'search'} size={18} />
		</button>
	</ReglagesListe>
{/if}

<style>
	/*  Au bureau le champ est toujours là : la loupe n'existe qu'au téléphone. */
	.bascule-recherche {
		display: none;
	}
	@media (max-width: 767px) {
		.bascule-recherche {
			display: inline-flex;
			align-items: center;
			justify-content: center;
			width: 44px;
			height: 44px;
			padding: 0;
			border: 1px solid var(--color-border-champ);
			border-radius: var(--radius);
			background: var(--color-surface);
			color: var(--color-text-muted);
			cursor: pointer;
		}
		.bascule-recherche:focus-visible {
			outline: 2px solid var(--color-primary);
		}
	}
</style>
