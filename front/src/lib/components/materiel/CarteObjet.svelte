<!--
  La carte d'une clé, d'un matériel ou d'un consommable (#4362, #4415), sur le squelette de `CarteModifiable`. Repliée,
  elle répond à « où est-il ? » et porte le geste du moment ; ouverte, elle dit qui l'a, et tout
  le reste. Le QR code de l'étiquette ouvre CETTE carte (`#objet-<id>`).

  🗑️ ne s'offre qu'à l'administration, aux Archives : l'historique part avec la fiche.
-->
<script lang="ts">
	import type { ObjetCommun } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import CarteModifiable from '#lib/components/CarteModifiable.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { MATERIEL } from '#lib/entites/materiel.ts';
	import { t } from '#lib/i18n/index.ts';
	import {
		classeObjet,
		estStock,
		etatObjet,
		natureObjet,
		type SaisieObjet,
	} from '#lib/materiel.ts';
	import type { GestesObjet } from '#lib/materiel-gestes.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { isAdmin } from '#lib/stores/auth.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import ApercuObjet from './ApercuObjet.svelte';
	import CorpsObjet from './CorpsObjet.svelte';
	import FormulaireObjet from './FormulaireObjet.svelte';

	export let objet: ObjetCommun;
	export let gestes: GestesObjet;
	export let expanded = false;
	export let enEdition = false;
	export let saisie: SaisieObjet;
	export let enregistrement = false;
	export let rangements: string[] = [];

	export let onBasculer: () => void;
	export let onModifier: () => void;
	export let onAnnuler: () => void;
	export let onEnregistrer: () => void;
	export let onArchiver: (archivee: boolean) => void;
	export let onSupprimer: () => void;
	/** Une photo ajoutée ou retirée pendant la correction : la fiche est déjà à jour. */
	export let onPhotos: (maj: ObjetCommun) => void;

	$: etat = etatObjet(objet.etat);
	$: stock = estStock(objet);
	$: plusieurs = !stock && objet.quantite > 1;
	$: place = $t('{n} sur {total} à sa place', {
		n: fmtNombre(objet.disponibles),
		total: fmtNombre(objet.quantite),
	});
	$: enRetard = objet.sorties.some((d) => d.en_retard);
</script>

<CarteModifiable
	entite={MATERIEL}
	ancreId="objet-{objet.id}"
	quoi={$t(natureObjet(objet.nature).objet)}
	titre="{objet.repere}{SEPARATEUR.tiret}{objet.libelle}"
	classe={classeObjet(objet.nature, $t)}
	{expanded}
	{enEdition}
	peutModifier
	archive={objet.archivee}
	titreRestaurer={$t('Restaurer — la fiche revient dans la liste')}
	{onBasculer}
	{onModifier}
	{onAnnuler}
	{onArchiver}
>
	<svelte:fragment slot="tags">
		<Badge teinte={etat.badge}>
			{#if stock && objet.etat === 'disponible'}
				{$t('{n} en stock', { n: fmtNombre(objet.quantite) })}
			{:else}
				{plusieurs && objet.etat === 'disponible' ? place : $t(etat.label)}
			{/if}
		</Badge>
		{#if plusieurs && objet.disponibles > 0 && objet.etat !== 'disponible'}
			<Badge teinte="badge-gray">{place}</Badge>
		{/if}
		{#if enRetard}<Badge teinte="badge-red">{$t('En retard')}</Badge>{/if}
		{#if objet.a_verifier && !objet.archivee}
			<Badge teinte="badge-yellow">{$t('À vérifier')}</Badge>
		{/if}
		<BadgePerimetre libelle={objet.ouvre_libelle} />
	</svelte:fragment>

	<svelte:fragment slot="apercu">
		<ApercuObjet {objet} {gestes} deplie={expanded || enEdition} />
	</svelte:fragment>

	<svelte:fragment slot="gestes-archive">
		{#if $isAdmin}
			<button
				class="btn-icon-danger"
				aria-label={$t('Supprimer la fiche')}
				title={$t('Supprimer — avec son historique et ses photos')}
				on:click|stopPropagation={onSupprimer}
			>
				<IconeAction icone="trash-2" />
			</button>
		{/if}
	</svelte:fragment>

	<svelte:fragment slot="edition">
		<FormulaireObjet
			bind:saisie
			etat="edition"
			{rangements}
			objetId={objet.id}
			{enregistrement}
			{onEnregistrer}
			{onAnnuler}
			{onPhotos}
		/>
	</svelte:fragment>

	<svelte:fragment slot="detail">
		<CorpsObjet {objet} {gestes} />
	</svelte:fragment>
</CarteModifiable>
