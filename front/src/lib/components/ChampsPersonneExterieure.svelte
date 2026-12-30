<!--
  **Les champs d'une personne extérieure** — l'infirmière, le proche, l'artisan à qui
  un badge du lot est confié (#3777) : sa fonction et son nom, requis ; un téléphone et
  un courriel, s'il le faut.

  Rendus par les deux écrans qui confient un badge : le conseil (`FormulaireAcces`) et
  le copropriétaire du lot (`ConfierBadge`, Mes lots & accès), et par celui qui confie une
  clé ou un matériel de la copropriété (`materiel/FormulaireConfier`, #4362). La saisie et ses règles
  vivent dans `#lib/personne-exterieure` ; ce composant ne fait que la lier.
-->
<script lang="ts">
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import type { PersonneExterieureSaisie } from '#lib/api/acces.ts';
	import {
		COURRIEL_MAX,
		FONCTIONS_SUGGEREES,
		FONCTION_MAX,
		NOM_PERSONNE_MAX,
		TELEPHONE_MAX,
	} from '#lib/personne-exterieure.ts';
	import { t } from '#lib/i18n/index.ts';

	export let personne: PersonneExterieureSaisie;
	/** Le préfixe des identifiants : deux formulaires peuvent être ouverts à la fois. */
	export let prefixe = 'personne-ext';
	/** Qui lira la fiche, et quand elle s'efface — sans elle, ce qui vaut d'un badge. */
	export let aide: string | undefined = undefined;
</script>

<div class="personne-exterieure">
	<label class="field" for="{prefixe}-fonction">
		<span>{$t('Fonction')}<EtoileRequis vide={!personne.fonction.trim()} /></span>
		<input
			id="{prefixe}-fonction"
			type="text"
			list="{prefixe}-fonctions"
			maxlength={FONCTION_MAX}
			bind:value={personne.fonction}
			placeholder={$t('Infirmière, fils, plombier…')}
		/>
		<datalist id="{prefixe}-fonctions">
			{#each FONCTIONS_SUGGEREES as f (f)}
				<option value={$t(f)}></option>
			{/each}
		</datalist>
	</label>
	<label class="field" for="{prefixe}-nom">
		<span>{$t('Nom')}<EtoileRequis vide={!personne.nom.trim()} /></span>
		<input
			id="{prefixe}-nom"
			type="text"
			maxlength={NOM_PERSONNE_MAX}
			autocomplete="off"
			bind:value={personne.nom}
		/>
	</label>
	<label class="field" for="{prefixe}-telephone">
		{$t('Téléphone')}
		<input
			id="{prefixe}-telephone"
			type="tel"
			maxlength={TELEPHONE_MAX}
			autocomplete="off"
			bind:value={personne.telephone}
		/>
	</label>
	<label class="field" for="{prefixe}-courriel">
		{$t('Courriel')}
		<input
			id="{prefixe}-courriel"
			type="email"
			maxlength={COURRIEL_MAX}
			autocomplete="off"
			bind:value={personne.courriel}
		/>
	</label>
	<p class="aide">
		{aide ??
			$t(
				"Lu par le conseil syndical et les copropriétaires du lot seulement. La fiche s'efface dès que le badge est repris ou change de mains.",
			)}
	</p>
</div>

<style>
	.personne-exterieure {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
		gap: 0 1rem;
	}
	.aide {
		grid-column: 1 / -1;
	}
</style>
