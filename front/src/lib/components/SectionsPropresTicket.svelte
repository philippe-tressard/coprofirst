<!--
  SectionsPropresTicket.svelte — les sections 1 à 3 du formulaire d'une AFFAIRE
  (actualités comprises) : ce qu'elle a de PROPRE, avant les champs communs
  (`ChampsCommuns`, sections 4 à 13). Le Titre, la Catégorie (« Actualité » en
  tête), puis l'Équipement et le Suivi — et, avant eux, le raccourci qui reprend
  une affiche de hall.

  Extrait de `FormulaireTicket` le 13/12/2026 (#3459) : le formulaire collait à
  son plafond de 500 lignes sur ses six derniers commits. Comme ses deux enfants
  (`SectionsSpecifiquesTicket`, `SectionsEquipementSuiviTicket`), il ne décide de
  rien : la présence des sections reste gouvernée par la déclaration `TICKET` et
  l'état que le formulaire lui passe ; chaque valeur REMONTE au formulaire par une
  prop liée, qui seul compose la charge utile.
-->
<script lang="ts">
	import SectionTitre from '#lib/components/SectionTitre.svelte';
	import SectionsSpecifiquesTicket from '#lib/components/SectionsSpecifiquesTicket.svelte';
	import SectionsEquipementSuiviTicket from '#lib/components/SectionsEquipementSuiviTicket.svelte';
	import PhraseModeSaisie from '#lib/components/PhraseModeSaisie.svelte';
	import RepriseAnnonceHall from '#lib/components/RepriseAnnonceHall.svelte';
	import PropositionCroisee from '#lib/components/PropositionCroisee.svelte';
	import type { PrefillActualite } from '#lib/actualite-prefill.ts';
	import type { Etat, IdSection } from '#lib/entites/types.ts';
	import { estModerateur } from '#lib/stores/auth.ts';
	import { CATEGORIE_ACTUALITE, optionsCategorie, optionsDuTicket } from '#lib/tickets.ts';
	import { t } from '#lib/i18n/index.ts';

	export let etat: Etat;
	export let modeEdition: boolean;
	/** Les sections éteintes par la nature de l'affaire (`sectionsInactives`). */
	export let inactives: Partial<Record<IdSection, string>>;
	/** Saisie Essentielle (#2595) : l'Équipement et le Suivi vont dans « Plus de détails ». */
	export let essentielle: boolean;
	export let categories: ReturnType<typeof optionsCategorie>;
	export let titre: string;
	export let description: string;
	export let photos: string[];
	export let perimetreCible: string[];
	export let categorie: string;
	export let statut: string;
	export let options: ReturnType<typeof optionsDuTicket>;
	export let equipement: string;

	//  Le pré-remplissage depuis une affiche de hall (#832) produit une actualité.
	//  Ce n'est pas une présélection (`lint:choix-requis`) : c'est la réponse au
	//  geste « reprendre cette affiche », que le conseil vient de faire.
	function appliquerReprise(p: PrefillActualite) {
		({ titre, description } = p);
		photos = p.photos;
		perimetreCible = p.perimetreCible;
		categorie = CATEGORIE_ACTUALITE;
	}
</script>

<!--  Le pré-remplissage depuis une affiche vient AVANT le titre : c'est un
      raccourci qui REMPLIT le formulaire, pas une section de l'entité. Il
      produit une actualité — le conseil seul la publie. -->
{#if $estModerateur}
	<RepriseAnnonceHall {modeEdition} on:reprise={(e) => appliquerReprise(e.detail)} />
{/if}

<PhraseModeSaisie />

<SectionTitre
	id="titre"
	bind:valeur={titre}
	placeholder={$t('Ex : Ascenseur bâtiment A en panne')}
	maxlength={200}
/>

<!--  2 et 3 — Catégorie (« Actualité » en tête), Équipement, Suivi : ce
      que l'affaire a de PROPRE. Les sections éteintes par la nature y sont
      rendues grisées, à leur rang. -->
<SectionsSpecifiquesTicket {etat} OPTIONS_CATEGORIE={categories} bind:categorie />
{#if !essentielle}
	<SectionsEquipementSuiviTicket
		{etat}
		{modeEdition}
		{inactives}
		bind:categorie
		bind:statut
		bind:options
		bind:equipement
	/>
{/if}
<PropositionCroisee bind:equipement bind:perimetreCible actif={!inactives.equipement} />
