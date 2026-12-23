<!--
  Admin › Lots — les contrôles du plan des lots (#3931, spec §4) : ce qui ne tombe pas juste entre
  le dessin et la base, avec un bouton qui ouvre le niveau et montre les zones en cause. Un écart
  est un regard à porter, jamais une faute : le plan reste enregistré.
-->
<script lang="ts">
	import type { AlertePlan, ControlesPlan } from '#lib/api/index.ts';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { t, tn } from '#lib/i18n/index.ts';
	import { phraseAlerte } from '#lib/plan/alertes.ts';
	import { fmtNombre } from '#lib/utils.ts';

	export let controles: ControlesPlan;
	export let onMontrer: (alerte: AlertePlan) => void;
</script>

<p class="muted places">
	{$tn(
		'{places} lot placé sur {total}.',
		'{places} lots placés sur {total}.',
		controles.lots_places,
		{
			places: fmtNombre(controles.lots_places),
			total: fmtNombre(controles.lots_total),
		},
	)}
</p>
{#if controles.alertes.length}
	<SectionRepliee titre={$t('À vérifier')} compte={controles.alertes.length}>
		<ul>
			{#each controles.alertes as a, i (i)}
				<li>
					<span><strong>{a.lieu}</strong> {phraseAlerte(a, $t, $tn)}</span>
					{#if a.niveau_id !== null}
						<button class="btn btn-outline btn-sm montrer" on:click={() => onMontrer(a)}>
							{$t('Montrer sur le plan')}
						</button>
					{/if}
				</li>
			{/each}
		</ul>
	</SectionRepliee>
{/if}

<style>
	.places {
		margin: 1rem 0 0;
	}
	ul {
		margin: 0.5rem 0 0;
		padding: 0;
		list-style: none;
	}
	li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.8rem;
		padding: 0.4rem 0;
		border-bottom: 1px solid var(--color-border);
	}
	li > span {
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.btn {
		flex-shrink: 0;
	}
	/*  Le plan se dessine au bureau : au téléphone, l'éditeur que ce bouton ouvre n'est pas là. */
	@media (max-width: 767px) {
		.montrer {
			display: none;
		}
	}
</style>
