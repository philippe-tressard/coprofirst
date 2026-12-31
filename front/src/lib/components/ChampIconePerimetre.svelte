<!--
  Le champ « Icône » d'un périmètre — la grille et ce qu'elle décide.

  Sorti de `ChampsPerimetre` le 31/12/2026 (#4437) : la création le propose à son
  tour, et une icône ne se choisissait qu'en rouvrant le périmètre qu'on venait
  de créer. Une seule écriture de la liste, du libellé et de l'aide.
-->
<script lang="ts">
	import GrilleIcones from '#lib/components/GrilleIcones.svelte';
	import { ICONES_PERIMETRE } from '#lib/perimetres/index.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Le nom retenu, lié ; `''` = aucune. */
	export let valeur: string;
</script>

<div class="field">
	<span class="libelle-groupe">{$t('Icône')}</span>
	<GrilleIcones icones={ICONES_PERIMETRE} bind:valeur aucune libelle={$t('Icône')} />
	<span class="aide">{$t('Affichée sur la pastille du sélecteur, devant le libellé.')}</span>
</div>
