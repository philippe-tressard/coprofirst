<!--
  **Une personne qu'une fiche NOMME** (#3780) — son nom, lien vers sa fiche, qu'elle ait un
  compte ou non (#3972) ; « Sans compte » quand on ne la connaît que par un bail ou par le fichier des
  lots ; ses coordonnées si l'appelant les demande. Sur sa propre fiche, son nom ne renvoie
  pas à lui-même.

  Un compte technique cité par un lot arrive ici sans `id` ni `source` : ni lien, ni
  pastille, ni coordonnées — le serveur ne les sert pas au conseil. Sur la fiche qu'une
  personne lit d'elle-même (#4026), les autres n'ont que leur nom.
-->
<script lang="ts">
	import type { PersonneLiee, PersonneNommee } from '#lib/api/index.ts';
	import { ficheDemandee, versFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import LiensContact from '#lib/components/LiensContact.svelte';
	import { lieu } from '#lib/lieu.svelte.ts';

	export let personne: PersonneNommee & Partial<PersonneLiee>;
	/** Le téléphone et l'adresse, sous le nom. */
	export let coordonnees = false;

	$: ouverte = ficheDemandee($lieu.url.searchParams);
	$: ici = ouverte?.type === 'personne' && ouverte.id === personne.id;
</script>

{#if personne.id && !ici}
	<a href={versFiche($lieu.url, 'personne', personne.id)}>{personne.nom}</a>
{:else if personne.fiche_sans_compte}
	<a href={versFiche($lieu.url, 'sans-compte', personne.fiche_sans_compte)}>{personne.nom}</a>
{:else}
	{personne.nom}
{/if}
{#if !personne.id && personne.source}
	<span class="badge badge-gray">{$t('Sans compte')}</span>
{/if}
{#if coordonnees && (personne.telephone || personne.courriel)}
	<span class="coordonnees">
		<LiensContact telephone={personne.telephone} courriel={personne.courriel} />
	</span>
{/if}

<style>
	.coordonnees {
		display: flex;
		flex-wrap: wrap;
		gap: 0.15rem 0.6rem;
		margin-top: 0.2rem;
		font-size: var(--fs-sm);
		overflow-wrap: anywhere;
	}
</style>
