<!--
  **Ce qu'il faut savoir d'un lot selon le règlement** (#2215, #2251) — ses alertes. Écrit ici
  UNE fois pour les endroits qui montrent un lot : sa fiche, la carte d'un lot possédé, le lot
  d'un locataire qui en possède aussi.

  🔴 Les CHIFFRES n'y sont pas (#2251, maquette A du 25/10/2026) : la part de chaque lot se
  lit dans le tableau croisé « Mes charges selon le règlement » (`TableauCharges`), une
  colonne par lot, celle du lot choisi surlignée. Le lien qui y renvoyait est retiré
  (#4034). La désignation (situé dans, desservi par) reste au-dessus, dans
  `CaracteristiquesLot`.

  Les alertes viennent du serveur (`utils/alertes_lot`) et se rendent par `ConstatsLots`.
-->
<script lang="ts">
	import ConstatsLots from '#lib/components/ConstatsLots.svelte';
	import type { MonLot } from '#lib/api/index.ts';

	export let lot: Pick<MonLot, 'alertes'>;
</script>

{#if lot.alertes?.length}
	<div class="alertes">
		<ConstatsLots constats={lot.alertes} />
	</div>
{/if}

<style>
	.alertes {
		margin-top: 0.75rem;
	}
</style>
