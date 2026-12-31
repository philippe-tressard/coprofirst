<!--
  Des demandes en cartes (#4370), une seule dépliée à la fois : les ouvertes et les closes se
  partagent `ouverte`, d'un bloc à l'autre.
-->
<script lang="ts">
	import type { DemandeDetail, DemandeLigne } from '#lib/api/index.ts';
	import { basculer } from '#lib/accordeon.ts';
	import CarteDemande from './CarteDemande.svelte';

	export let demandes: DemandeLigne[];
	export let ouverte: number | null;
	export let revision: number;
	export let onChange: (maj: DemandeDetail) => void;
	export let onSupprimee: (id: number) => void;
	export let onAjouterAuStock: (type: string) => void;
</script>

{#each demandes as d (d.id)}
	<CarteDemande
		demande={d}
		expanded={ouverte === d.id}
		{revision}
		onBasculer={() => (ouverte = basculer(ouverte, d.id))}
		{onChange}
		onSupprimee={() => onSupprimee(d.id)}
		{onAjouterAuStock}
	/>
{/each}
