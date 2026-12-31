<!--
  « Réapprovisionner » le stock d'un consommable (#4415) : ce qu'on AJOUTE, jamais le nouveau
  total. Deux personnes qui rangent chacune une boîte s'additionnent ainsi, au lieu que la
  seconde écrase la première. Un compte faux se corrige par le crayon de la fiche.
-->
<script lang="ts">
	import type { ObjetCommun } from '#lib/api/index.ts';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { STOCK_MAX } from '#lib/materiel.ts';

	export let objet: ObjetCommun;
	export let enCours = false;
	export let onAnnuler: () => void;
	export let onAjouter: (nombre: number) => void;

	/** Un champ de nombre vidé rend `null`. */
	let nombre: number | null = null;

	$: max = STOCK_MAX - objet.quantite;
	$: valable = Number.isInteger(nombre) && nombre! >= 1 && nombre! <= max;
</script>

<GesteEnPlace
	{enCours}
	desactive={!valable}
	libelle={$t('Ajouter au stock')}
	{onAnnuler}
	onValider={() => onAjouter(nombre!)}
>
	<label class="field">
		<span>{$t('Combien en ajouter')}<EtoileRequis vide={!nombre} /></span>
		<input type="number" inputmode="numeric" min="1" {max} bind:value={nombre} required />
	</label>
</GesteEnPlace>
