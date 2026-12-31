<!--
  Une demande de badge dans la liste du conseil (#4370). Repliée : quoi, pour quel lot, qui,
  pourquoi, où elle en est. Son id est l'ancre des liens (`#demande-acces-<id>`) : la cloche,
  Comptes & accès, l'administration et la fiche d'une personne ouvrent CETTE carte.
-->
<script lang="ts">
	import type { DemandeDetail, DemandeLigne } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import CarteListe from '#lib/components/CarteListe.svelte';
	import EnteteCarte from '#lib/components/EnteteCarte.svelte';
	import { classeDemande, etatDemande, objetDemande, raisonLabel } from '#lib/demandes-acces.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import CorpsDemande from './CorpsDemande.svelte';

	export let demande: DemandeLigne;
	export let expanded = false;
	export let revision = 0;
	export let onBasculer: () => void;
	export let onChange: (maj: DemandeDetail) => void;
	export let onSupprimee: () => void;
	export let onAjouterAuStock: (type: string) => void;

	$: etat = etatDemande(demande, $t);
</script>

<CarteListe
	id="demande-acces-{demande.id}"
	quand={demande.cree_le}
	classe={classeDemande(demande.type, $t)}
	{expanded}
	onDeplier={onBasculer}
>
	<EnteteCarte
		titre={objetDemande(demande) + SEPARATEUR.tiret + demande.lot}
		basculable
		on:toggle={onBasculer}
	>
		<svelte:fragment slot="apercu">
			<p class="text-muted-sm qui">
				{demande.demandeur_nom}{SEPARATEUR.point}{$t('motif : {motif}', {
					motif: $t(raisonLabel(demande.raison)),
				})}
			</p>
			{#if demande.commentaire && !expanded}
				<p class="clamp-3 qui">{demande.commentaire}</p>
			{/if}
		</svelte:fragment>
		<svelte:fragment slot="tags">
			{#if demande.sans_compte}<Badge teinte="badge-gray">{$t('Sans compte')}</Badge>{/if}
			<Badge teinte={etat.badge}>{etat.label}</Badge>
		</svelte:fragment>
	</EnteteCarte>
	{#if expanded}
		<div class="carte-corps corps">
			<CorpsDemande
				demandeId={demande.id}
				{revision}
				{onChange}
				{onSupprimee}
				onPlusTard={onBasculer}
				onAjouterAuStock={() => onAjouterAuStock(demande.type)}
			/>
		</div>
	{/if}
</CarteListe>

<style>
	.qui {
		margin: 0.2rem 0 0;
		overflow-wrap: anywhere;
	}
	.corps {
		padding: 0 1.1rem 1rem;
	}
</style>
