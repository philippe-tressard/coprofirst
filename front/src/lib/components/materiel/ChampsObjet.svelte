<!--
  La FICHE d'une clé, d'un matériel ou d'un consommable (#4362, #4415), à la création comme à la correction. Un nom et
  un rangement suffisent : le repère se pose seul, la quantité vaut un, le reste est plié.
  Vider un tiroir de vingt clés doit prendre dix minutes, pas une soirée.

  Comme `ChampsEquipement`, il ne porte ni `<form>`, ni pied, ni titre. Ses sections sont
  celles de la déclaration (`#lib/entites/materiel`), dans l'ordre du cadre.
-->
<script context="module" lang="ts">
	let compteur = 0;
</script>

<script lang="ts">
	import type { ObjetCommun } from '#lib/api/index.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import LibelleGroupe from '#lib/components/LibelleGroupe.svelte';
	import PerimetrePicker from '#lib/components/PerimetrePicker.svelte';
	import SectionFormulaire from '#lib/components/SectionFormulaire.svelte';
	import SectionTitre from '#lib/components/SectionTitre.svelte';
	import { libellePerimetre } from '#lib/apercu-perimetre.ts';
	import { MATERIEL } from '#lib/entites/materiel.ts';
	import { libelleSection, sectionPresente, type Etat } from '#lib/entites/types.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import {
		LIBELLE_OBJET_MAX,
		NATURES_OBJET,
		NOTE_OBJET_MAX,
		RANGEMENT_MAX,
		REPERE_MAX,
		bornesQuantite,
		estStock,
		natureObjet,
		sansQuantite,
		type SaisieObjet,
	} from '#lib/materiel.ts';
	import { pliageDe, requisDe } from '#lib/pliage.ts';
	import PhotosObjet from './PhotosObjet.svelte';

	export let saisie: SaisieObjet;
	export let etat: Etat = 'creation';
	/** Les rangements déjà employés, proposés à la frappe. */
	export let rangements: string[] = [];
	/** La fiche corrigée : ses photos s'envoient une à une. */
	export let objetId: number | null = null;
	/** Une photo part : le formulaire attend avant de s'enregistrer. */
	export let envoi = false;
	export let onPhotos: (maj: ObjetCommun) => void = () => {};

	const id = `objet-commun-${++compteur}`;

	$: type = natureObjet(saisie.nature);
	$: stock = estStock(saisie);
	$: bornes = bornesQuantite(saisie.nature);
	$: vide = sansQuantite(saisie);
	$: ouvre = $libellePerimetre(saisie.perimetre_cible, `${id}-ouvre`);
	$: noteSaisie = !!saisie.note.trim();
</script>

<SectionTitre
	id="{id}-nom"
	libelle={$t('Nom')}
	bind:valeur={saisie.libelle}
	maxlength={LIBELLE_OBJET_MAX}
	placeholder={$t(type.exemple)}
/>

{#if sectionPresente(MATERIEL, etat, 'nature')}
	<SectionFormulaire
		titre={$t('Type')}
		requis={requisDe(MATERIEL, 'nature')}
		rempli
		idTitre="{id}-type"
	>
		<ChoixPastilles
			options={NATURES_OBJET.map((n) => ({ val: n.val, label: $t(n.label) }))}
			bind:valeur={saisie.nature}
			tous={false}
			libelle={$t('Type')}
		/>
	</SectionFormulaire>
{/if}

<SectionFormulaire
	titre={$t('Rangement')}
	requis={requisDe(MATERIEL, 'suivi')}
	rempli={!!saisie.rangement.trim() && !vide}
>
	<div class="form-grid form-grid-2">
		<div class="field">
			<LibelleGroupe titre={libelleSection('perimetre', $t)} id="{id}-ou">
				<PerimetrePicker bind:value={saisie.rangement_perimetre} titre="" requis={false} />
			</LibelleGroupe>
		</div>
		<label class="field">
			<span>{$t('Lieu exact')}<EtoileRequis vide={!saisie.rangement.trim()} /></span>
			<input
				bind:value={saisie.rangement}
				maxlength={RANGEMENT_MAX}
				list="{id}-rangements"
				placeholder={$t('Boîte à clés du local vélos, crochet 4')}
				required
			/>
		</label>
		<label class="field">
			<span>{stock ? $t('En stock') : $t('Quantité')}<EtoileRequis {vide} /></span>
			<input
				type="number"
				min={bornes.min}
				max={bornes.max}
				bind:value={saisie.quantite}
				required
			/>
			<span class="aide">
				{!stock
					? $t('Les exemplaires identiques, sous un seul repère.')
					: etat === 'creation'
						? $t('Ce qu’il en reste, à la pièce.')
						: $t(
								'Recomptez d’abord : ce total remplace le stock. Pour en ajouter, prenez « Réapprovisionner ».',
							)}
			</span>
		</label>
		<label class="field">
			{$t('Repère sur l’étiquette')}
			<input
				bind:value={saisie.repere}
				maxlength={REPERE_MAX}
				placeholder={type.repere}
				required={etat !== 'creation'}
			/>
			<span class="aide">
				{etat === 'creation'
					? $t('Vide, le numéro suivant de la série.')
					: $t('Le changer oblige à réimprimer l’étiquette.')}
			</span>
		</label>
	</div>
	<datalist id="{id}-rangements">
		{#each rangements as r (r)}<option value={r}></option>{/each}
	</datalist>
</SectionFormulaire>

{#if saisie.nature === 'cle'}
	<SectionFormulaire
		titre={$t('Ce qu’elle ouvre')}
		pliable={pliageDe(MATERIEL, 'perimetre')}
		requis={requisDe(MATERIEL, 'perimetre')}
		rempli={saisie.perimetre_cible.length > 0}
		valeurModifiee={saisie.perimetre_cible.length > 0}
		resume={ouvre || $t('non précisé')}
	>
		<PerimetrePicker bind:value={saisie.perimetre_cible} titre="" requis={false} />
	</SectionFormulaire>
{/if}

<SectionFormulaire
	titre={$t('Note|fiche')}
	pliable={pliageDe(MATERIEL, 'description')}
	requis={requisDe(MATERIEL, 'description')}
	rempli={noteSaisie}
	valeurModifiee={noteSaisie}
	resume={noteSaisie ? $t('renseignée') : $t('aucune')}
	pour="{id}-note"
>
	<div class="field">
		<textarea id="{id}-note" rows="3" maxlength={NOTE_OBJET_MAX} bind:value={saisie.note}
		></textarea>
	</div>
</SectionFormulaire>

<SectionFormulaire
	titre={$t('Photos')}
	pliable={pliageDe(MATERIEL, 'pieces_jointes')}
	requis={requisDe(MATERIEL, 'pieces_jointes')}
	rempli={saisie.photos.length > 0}
	resume={saisie.photos.length
		? $tn('{n} photo', '{n} photos', saisie.photos.length)
		: $t('aucune')}
>
	<PhotosObjet
		id="{id}-photos"
		bind:urls={saisie.photos}
		bind:envoi
		{objetId}
		onChange={onPhotos}
	/>
</SectionFormulaire>
