<!--
  SectionSuiviSuite.svelte — la section SUIVI d'une Suite (`EvolForm`) : les états
  en pastilles, celui de l'état courant actif à l'ouverture.

  Extrait d'`EvolForm` le 13/12/2026 (#3459) : le formulaire collait à son plafond
  de 500 lignes sur six de ses huit derniers commits. Il garde ce qui décide — la
  section n'existe que s'il y a un état à proposer, le TYPE de l'entrée se déduit
  de l'état choisi (`typeDeLEntree`), et le libellé de l'état courant, traduit, lui
  arrive en `badge` ; ce composant rend la rangée et remonte l'état choisi.

  ## UN SEUL POINT D'ENTRÉE, ET LE GESTE SE LIT DANS LES PASTILLES (#426)

  Ce formulaire commençait par une rangée de deux pastilles — « 💬 Commentaire »
  et « 🔄 Changement d'état » — au-dessus d'un formulaire ouvert par un bouton
  💬 : l'utilisateur avait **déjà dit** ce qu'il voulait faire en cliquant, et la
  première pastille était un choix sans objet.

  > « le bouton commentaire n'a pas lieu d'être — il est présent sur le fil
  >   principal pour ouvrir un *nouveau commentaire* » (17/08/2026)

  Première tentative (18/08, matin) : deux boutons sur la carte, le geste figé
  par l'appelant. **Refusée à l'écran** — *« il manque le principal, la section
  Workflow avec les différentes pastilles »*.

  La forme retenue est plus simple, et c'est **UN** point d'entrée : le bouton 🔄
  ouvre le formulaire, dont la **section Workflow** porte les états en pastilles,
  **celle de l'état courant active**. Laisser la pastille telle quelle ne change
  rien : l'entrée est alors un commentaire. En choisir une autre fait avancer le
  suivi. Le même formulaire sert les deux gestes sans jamais les redemander, parce
  que **la réponse est déjà visible à l'écran**.

  C'est aussi ce qui supprime la question « et si je veux commenter ET changer
  l'état ? » : c'était déjà possible, mais il fallait le deviner.
-->
<script lang="ts">
	import DateDeFin from '#lib/components/DateDeFin.svelte';
	import type { SortieAConfirmer } from '#lib/stand-by.ts';
	import CaseStandBy from '#lib/components/CaseStandBy.svelte';
	import SectionWorkflow from '#lib/components/SectionWorkflow.svelte';
	import type { EntiteDeclaree } from '#lib/entites/types.ts';
	import { pliageDe } from '#lib/pliage.ts';

	export let idPrefixe: string;
	/** L'entité porteuse : c'est elle qui dit le PLIAGE, comme en édition. */
	export let entite: EntiteDeclaree;
	export let premiere: boolean;
	export let options: { value: string; label: string }[];
	/** L'état d'avant l'entrée (`currentStatut` d'`EvolForm`). */
	export let courant: string;
	/** L'état choisi, lié — en correction, celui que l'entrée avait enregistré. */
	export let nouveauStatut: string;
	/** Le libellé de l'état courant, déjà traduit ; vide en correction. */
	export let badge: string;
	/** ⏸ La coche est-elle offerte ? (`CaseStandBy`) */
	export let avecStandBy = false;
	export let coche = false;
	export let reprise = '';
	/** 📅 La Suite clôt un dossier « à confirmer » : sa date de fin se choisit. */
	export let sortie: SortieAConfirmer | null = null;
	export let dateFin = '';
</script>

<!--  Suivi : l'état COURANT actif à l'ouverture ; le garder tel quel fait
      de l'entrée un simple commentaire (R3, #423 · §9 septies et quater). -->
<SectionWorkflow
	{premiere}
	pliable={pliageDe(entite, 'suivi')}
	idTitre="{idPrefixe}-workflow-titre"
	{options}
	valeur={nouveauStatut || courant}
	{badge}
	on:choisir={(e) => (nouveauStatut = e.detail)}
>
	{#if sortie}
		<DateDeFin {idPrefixe} {sortie} bind:saisie={dateFin} />
	{/if}
	{#if avecStandBy}
		<CaseStandBy {idPrefixe} bind:coche bind:reprise />
	{/if}
</SectionWorkflow>
