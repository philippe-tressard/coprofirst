<!--
  Les deux champs d'une rubrique des consignes de la fiche arrivant : son titre et son
  texte. Écrits une fois pour le français (`ConsignesArrivant`) et pour l'anglais
  (`ConsignesArrivantAnglais`), qui les recopiaient à une langue près (#3820).

  `lang` dit la langue qu'on y saisit (le lecteur d'écran la prononce bien) ; sans lui,
  la langue de la page.
-->
<script lang="ts">
	import type { ConsigneArrivant } from '#lib/api/index.ts';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import { t } from '#lib/i18n/index.ts';

	/**  La rubrique saisie : le parent la lie (`bind:rubrique={saisie[i]}`) pour lire ce qu'on tape. */
	export let rubrique: ConsigneArrivant;
	export let lang: string | undefined = undefined;
</script>

<label class="field">
	<span>{$t('Titre|rubrique')}<EtoileRequis vide={!rubrique.titre.trim()} /></span>
	<input type="text" maxlength="120" {lang} bind:value={rubrique.titre} />
</label>
<label class="field">
	<span>{$t('Texte')}<EtoileRequis vide={!rubrique.contenu.trim()} /></span>
	<textarea rows="5" maxlength="4000" {lang} bind:value={rubrique.contenu}></textarea>
</label>
