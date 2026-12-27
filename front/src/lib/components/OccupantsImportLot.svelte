<!--
  Les occupants d'une ligne de l'import des lots : qui la ligne nomme, à quel titre, et s'il est
  rattaché au lot. Une personne nommée sans être rattachée se dit, avec le geste à faire : la
  correction d'une ligne ne rattache que les personnes qu'elle ajoute.
-->
<script lang="ts">
	import type { LigneImportLot } from '#lib/api/index.ts';
	import { COULEUR_TYPE_LIEN, typeLienAbrege } from '#lib/liens-lot.ts';
	import { t } from '#lib/i18n/index.ts';

	export let imp: LigneImportLot;
</script>

{#if imp.utilisateurs?.length}
	<div class="occupants-list">
		{#each imp.utilisateurs as occ, i (i)}
			<div class="occupant-tag">
				<span
					class="occ-role"
					style="color:{COULEUR_TYPE_LIEN[occ.type_lien] ?? 'var(--color-text-muted)'}"
				>
					{$t(typeLienAbrege(occ.type_lien))}
				</span>
				{#if occ.utilisateur}
					<span class:occupant-lie={occ.rattache} class:non-lie={!occ.rattache}>
						{occ.utilisateur.nom_affiche}
						{#if !occ.rattache}({$t('non rattaché')}){/if}
					</span>
				{:else}
					<span class="non-lie">{$t('Non lié')}</span>
				{/if}
			</div>
		{/each}
		{#if imp.utilisateurs.some((o) => o.utilisateur && !o.rattache)}
			<p class="text-muted-sm geste">
				{$t('Pour le rattacher : crayon, le retirer, puis « Ajouter ».')}
			</p>
		{/if}
	</div>
{:else if imp.nom_coproprietaire}
	<span class="non-lie">{$t('Non lié')}</span>
{:else}—{/if}

<style>
	.occupants-list {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
	}
	.occupant-tag {
		display: flex;
		gap: 0.35rem;
		align-items: baseline;
		font-size: var(--fs-sm);
	}
	.occ-role {
		font-weight: 600;
		font-size: var(--fs-2xs);
	}
	.occupant-lie {
		color: var(--color-success);
	}
	.non-lie {
		color: var(--color-warning-texte);
	}
	.geste {
		margin: 0;
	}
</style>
