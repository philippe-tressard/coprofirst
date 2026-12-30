<!--
  Affecter dans Hostachy (#4370) : ce que le badge va devenir, avant de l'écrire. Rien ne s'y
  saisit — le lot vient de la demande, et ce qu'il ouvre vient du lot.
-->
<script lang="ts">
	import type { DemandeDetail } from '#lib/api/index.ts';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { objetDemande } from '#lib/demandes-acces.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import FicheLignes from './FicheLignes.svelte';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let onValider: () => void;
	export let onAnnuler: () => void;
	export let libelleAnnuler: string | undefined = undefined;
	/** Le code n'est pas encore posé : il se change. */
	export let onChangerDeCode: () => void;
</script>

<GesteEnPlace libelle={$t('Affecter à ce lot')} {enCours} {onAnnuler} {libelleAnnuler} {onValider}>
	<FicheLignes
		lignes={[
			[$t('Badge'), objetDemande(demande) + SEPARATEUR.tiret + demande.codes.join(', ')],
			[$t('Lot'), demande.lot],
			[$t('En main'), demande.demandeur_nom],
			[$t('Ouvre'), demande.ouvre],
		]}
	/>
	<p class="aide">
		{$t(
			'Les accès viennent du lot et de vos réglages. Les autres copropriétaires de ce lot le verront aussi.',
		)}
	</p>
	<p>
		<button type="button" class="btn btn-outline btn-sm" on:click={onChangerDeCode}>
			{$t('Choisir un autre code')}
		</button>
	</p>
</GesteEnPlace>
