<!--
  Le bloc FACULTATIF de l'inscription (#4130) : après l'obligatoire, replié, avec la raison de
  répondre. Rien ici n'empêche de créer le compte ; un syndic, un mandataire ou un aidant ne le
  voit pas.
-->
<script lang="ts">
	import { aRepondu, questionsDe, type ArriveeEnSaisie } from '#lib/arrivee-declaree.ts';
	import SectionFormulaire from '#lib/components/SectionFormulaire.svelte';
	import { t } from '#lib/i18n/index.ts';
	import ChampsArrivee from './ChampsArrivee.svelte';

	export let statut: string;
	export let saisie: ArriveeEnSaisie;
</script>

{#if !questionsDe(statut).aucune}
	<div class="bloc-arrivee">
		<SectionFormulaire
			titre={$t('Votre arrivée ou votre achat')}
			pliable
			valeurModifiee={aRepondu(saisie)}
			resume={$t('non précisé')}
		>
			<ChampsArrivee uid="arrivee" {statut} bind:saisie />
		</SectionFormulaire>
		<p class="aide">
			{$t(
				'Pour aller plus vite : le conseil validera votre compte plus facilement. Vous pourrez aussi répondre plus tard.',
			)}
		</p>
	</div>
{/if}

<style>
	.bloc-arrivee {
		margin-bottom: 1rem;
	}
</style>
