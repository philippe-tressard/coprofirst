<!--
  Le FORMULAIRE d'une clé ou d'un matériel (#4362) : ses champs (`ChampsObjet`) et son pied, les
  mêmes à la création et à la correction. « Enregistrer » attend un nom, un rangement, et la fin
  de l'envoi d'une photo : partie sans elle, la fiche la perdrait sans un mot.
-->
<script lang="ts">
	import type { ObjetCommun } from '#lib/api/index.ts';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import type { Etat } from '#lib/entites/types.ts';
	import { objetIncomplet, type SaisieObjet } from '#lib/materiel.ts';
	import ChampsObjet from './ChampsObjet.svelte';

	export let saisie: SaisieObjet;
	export let etat: Etat = 'creation';
	export let rangements: string[] = [];
	export let objetId: number | null = null;
	export let enregistrement = false;
	export let onEnregistrer: () => void;
	export let onAnnuler: () => void;
	export let onPhotos: (maj: ObjetCommun) => void = () => {};

	let envoi = false;
</script>

<form on:submit|preventDefault={onEnregistrer}>
	<ChampsObjet bind:saisie bind:envoi {etat} {rangements} {objetId} {onPhotos} />
	<PiedFormulaire
		enCours={enregistrement}
		desactive={objetIncomplet(saisie) || envoi}
		on:annule={onAnnuler}
	/>
</form>
