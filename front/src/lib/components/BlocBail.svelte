<!--
  **Un bail, sous la personne qu'il concerne** : son lot, ses dates, ses badges, son
  inventaire et son historique (#3974). Un seul bloc pour les trois écrans — Espace CS ›
  Baux, « Gestion locative » du bailleur, « Mes lots » du locataire : ils ne diffèrent que
  par ce qu'on y peut faire, que l'appelant pose dans `gestes`. Le locataire n'en pose aucun
  et passe `modifiable` à faux : il lit.
-->
<script lang="ts">
	import type { Snippet } from 'svelte';
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import HistoriquePlie from '#lib/components/HistoriquePlie.svelte';
	import InventaireBail from '#lib/components/InventaireBail.svelte';
	import LignesHistoriqueBail from '#lib/components/LignesHistoriqueBail.svelte';
	import type { GesteBail, ObjetRemis } from '#lib/api/index.ts';
	import { entreeDuBail } from '#lib/bail.ts';
	import { fmtDateShort } from '#lib/date.ts';
	import { safeHtml } from '#lib/sanitize.ts';
	import { t } from '#lib/i18n/index.ts';

	export let bail: {
		id: number;
		statut: string;
		date_entree: string;
		date_entree_connue: boolean;
		date_sortie_prevue: string | null;
		date_sortie_reelle: string | null;
		notes?: string | null;
		objets: ObjetRemis[];
	};
	/**  « Bât. 2 / 12 » — vide tant que le lot n'est pas lu. */
	export let lieu = '';
	export let nature: string | null | undefined = null;
	/**  L'état du bail, quand l'en-tête de la carte ne suffit pas à le dire. */
	export let avecStatut = false;
	export let modifiable = false;
	/**  Lit l'historique — la route du bailleur, du conseil ou du locataire. */
	export let historique: (bailId: number) => Promise<GesteBail[]>;
	export let onObjets: (objets: ObjetRemis[]) => void = () => {};
	/**  Les boutons de la ligne du lot. */
	export let gestes: Snippet | undefined = undefined;
	/**  Le geste ouvert DANS la carte (#889). */
	export let enPlace: Snippet | undefined = undefined;
	/**  Entre les dates et l'inventaire : les caractéristiques du lot, les badges. */
	export let details: Snippet | undefined = undefined;
</script>

<div class="bloc-bail">
	<div class="entete-bail">
		<div class="lot-bail">
			{#if lieu}<span class="lbc-lot-badge">{lieu}</span>{/if}
			{#if nature}<span class="badge badge-gray type-lot">{nature}</span>{/if}
			{#if avecStatut}<BadgeStatutBail statut={bail.statut} compact />{/if}
		</div>
		<!--  Les gestes du bail, ensemble à droite : trois enfants d'un `space-between`
		      posaient « Terminer » au milieu de la ligne. -->
		{#if gestes}<div class="gestes-bail">{@render gestes()}</div>{/if}
	</div>

	{@render enPlace?.()}

	<div class="dates-bail">
		<span><strong>{$t('Entrée :')}</strong> {entreeDuBail(bail, $t, fmtDateShort)}</span>
		<span>
			<strong>{$t('Sortie prévue :')}</strong>
			{fmtDateShort(bail.date_sortie_prevue)}
		</span>
		{#if bail.date_sortie_reelle}
			<span>
				<strong>{$t('Sortie réelle :')}</strong>
				{fmtDateShort(bail.date_sortie_reelle)}
			</span>
		{/if}
	</div>

	{#if bail.notes}
		<div class="rich-content notes-bail">
			{@html safeHtml(bail.notes)}
		</div>
	{/if}

	{@render details?.()}

	<InventaireBail
		bailId={bail.id}
		objets={bail.objets}
		{modifiable}
		on:change={(e) => onObjets(e.detail)}
	/>

	<HistoriquePlie
		titre={$t('📁 Historique du bail')}
		titreVide={$t(
			'Aucun geste enregistré. Ceux d’avant la mise en service de cet historique n’y figurent pas.',
		)}
		charger={() => historique(bail.id)}
	>
		{#snippet liste(lignes: GesteBail[])}
			<LignesHistoriqueBail {lignes} />
		{/snippet}
	</HistoriquePlie>
</div>

<style>
	.bloc-bail {
		border-top: 1px solid var(--color-border);
		padding-top: 1rem;
		margin-top: 1rem;
	}
	.entete-bail {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 0.6rem;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
	.gestes-bail {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	.lot-bail {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	.type-lot {
		font-size: var(--fs-2xs);
		text-transform: capitalize;
	}
	.dates-bail {
		display: flex;
		gap: 0.5rem 2rem;
		font-size: var(--fs-md);
		margin-bottom: 0.75rem;
		flex-wrap: wrap;
	}
	.notes-bail {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
		margin-bottom: 0.75rem;
		font-style: italic;
	}
</style>
