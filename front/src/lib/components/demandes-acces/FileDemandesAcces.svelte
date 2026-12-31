<!--
  Les demandes de badge qui attendent, là où l'on ne les traite pas (#4370) : « Comptes & accès »
  de l'Espace CS et « À traiter » de l'administration. Une ligne par demande et un seul geste,
  « Traiter », qui ouvre la demande dans « Badges & télécommandes ».
-->
<script lang="ts">
	import type { DemandeLigne } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import { fmtDateShort } from '#lib/date.ts';
	import { adresseDemande, etatDemande, objetDemande, raisonLabel } from '#lib/demandes-acces.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	export let demandes: DemandeLigne[] = [];
</script>

{#each demandes as d (d.id)}
	{@const etat = etatDemande(d, $t)}
	<div class="pending-row card">
		<div class="pending-info">
			<strong>{d.demandeur_nom}</strong>
			<span class="text-muted-sm">
				{d.batiment_situation
					? `${d.batiment_situation}${SEPARATEUR.point}`
					: ''}{d.lot}{SEPARATEUR.point}{objetDemande(d)}{SEPARATEUR.point}{$t('motif : {motif}', {
					motif: $t(raisonLabel(d.raison)),
				})}
			</span>
			{#if d.commentaire}<span class="text-muted-sm clamp-3">{d.commentaire}</span>{/if}
			<span class="text-muted-sm etat">
				{fmtDateShort(d.cree_le)}
				<Badge teinte={etat.badge} compact>{etat.label}</Badge>
				{#if d.sans_compte}<Badge teinte="badge-gray" compact>{$t('Sans compte')}</Badge>{/if}
			</span>
		</div>
		<div class="pending-actions">
			<a
				class="btn btn-sm btn-primary"
				href={adresseDemande(d.id)}
				aria-label={$t('Traiter la demande de {nom}', { nom: d.demandeur_nom })}
			>
				{$t('Traiter')}
			</a>
		</div>
	</div>
{/each}

<style>
	.etat {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem;
	}
</style>
