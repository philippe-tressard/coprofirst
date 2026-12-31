<!--
  Ce que dit la carte REPLIÉE d'une clé ou d'un matériel (#4362) : où il est, qui l'a, et le
  geste du moment — « Je rends » si je l'ai, « Je prends » s'il en reste (« J'en prends » dans
  un stock, #4415), « Vu » pendant la tournée. Un appui, sans déplier : le registre n'est à jour que si le tenir ne coûte rien.
-->
<script lang="ts">
	import type { ObjetCommun } from '#lib/api/index.ts';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import { estStock, lemien, ouSeRange } from '#lib/materiel.ts';
	import type { GestesObjet } from '#lib/materiel-gestes.ts';

	export let objet: ObjetCommun;
	export let gestes: GestesObjet;
	/** Dépliée, la carte dit le reste et porte tous les gestes : l'aperçu se tait. */
	export let deplie = false;

	const { enCours } = gestes;

	$: mien = lemien(objet);
	$: fige = $enCours !== null;
	$: stock = estStock(objet);
</script>

{#if !deplie}
	<div class="apercu-objet">
		<div class="ou">
			{#if objet.disponibles > 0 || !objet.sorties.length}
				<div>📍 {ouSeRange(objet)}</div>
			{/if}
			{#each objet.sorties as d (d.id)}
				<div>
					{d.moi
						? $t('👤 Vous l’avez depuis le {date}', { date: fmtDate(d.pris_le) })
						: $t('👤 {nom}, depuis le {date}', {
								nom: d.fonction ? `${d.nom} (${d.fonction})` : d.nom,
								date: fmtDate(d.pris_le),
							})}
				</div>
			{/each}
		</div>
		{#if !objet.archivee}
			<div class="gestes">
				{#if objet.a_verifier}
					<button
						type="button"
						class="btn btn-sm btn-outline"
						disabled={fige}
						on:click|stopPropagation={() => gestes.vu(objet)}
					>
						{$t('Vu')}
					</button>
				{/if}
				{#if mien}
					{@const d = mien}
					<button
						type="button"
						class="btn btn-sm btn-primary"
						disabled={fige}
						on:click|stopPropagation={() => gestes.rendre(objet, d)}
					>
						{$t('Je rends')}
					</button>
				{:else if objet.disponibles > 0 && !objet.en_panne}
					<button
						type="button"
						class="btn btn-sm btn-primary"
						disabled={fige}
						on:click|stopPropagation={() =>
							stock ? gestes.consommer(objet) : gestes.prendre(objet)}
					>
						{stock ? $t('J’en prends') : $t('Je prends')}
					</button>
				{/if}
			</div>
		{/if}
	</div>
{/if}

<style>
	.apercu-objet {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 0.5rem 1rem;
		margin: 0.35rem 0;
		font-size: var(--fs-md);
		color: var(--color-text-muted);
	}
	.ou {
		flex: 1 1 14rem;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.gestes {
		display: flex;
		gap: 0.5rem;
	}
</style>
