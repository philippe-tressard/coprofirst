<!--
  **La fiche d'une personne SANS compte** (#3972) : le copropriétaire que seul le fichier des
  lots nomme, le locataire que seul un bail décrit. Les sections de la fiche d'une personne,
  moins celles qui n'existent que par un compte (mandats et délégations, dossiers,
  participation, compte). Rendu PUR, comme les deux autres.
-->
<script lang="ts">
	import { fiches, type FicheSansCompte } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import { sectionsDeLaPersonne, type SectionDeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import CadreFiche from './CadreFiche.svelte';
	import ChampsFiche from './ChampsFiche.svelte';
	import PersonneFiche from './PersonneFiche.svelte';
	import SectionFiche from './SectionFiche.svelte';
	import SectionsLotsEtBaux from './SectionsLotsEtBaux.svelte';
	import TableAccesFiche from './TableAccesFiche.svelte';

	export let fiche: FicheSansCompte;

	let sections: SectionDeFiche[];
	$: sections = [
		...sectionsDeLaPersonne(fiche, $t),
		{ code: 'acces', titre: $t('Badges et télécommandes'), compte: fiche.acces.length },
	];
</script>

<CadreFiche
	type="sans-compte"
	id={fiche.reference}
	titre={fiche.nom_affiche}
	urlPdf={fiches.urlPdfSansCompte(fiche.reference)}
	{sections}
	aVerifier={fiche.a_verifier}
>
	<svelte:fragment slot="pastilles">
		<Badge teinte="badge-gray">{$t('Sans compte')}</Badge>
	</svelte:fragment>

	<SectionFiche {sections} code="identite">
		<ChampsFiche>
			<dt>{$t('Lien')}</dt>
			<dd>{fiche.liens_libelles.join(', ')}</dd>
			{#if fiche.courriels.length}
				<dt>{$t('Courriel')}</dt>
				<dd>
					{#each fiche.courriels as courriel (courriel)}
						<div><a href="mailto:{courriel}">{courriel}</a></div>
					{/each}
				</dd>
			{/if}
			{#if fiche.telephones.length}
				<dt>{$t('Téléphone')}</dt>
				<dd>
					{#each fiche.telephones as telephone (telephone)}
						<div><a href="tel:{telephone}">{telephone}</a></div>
					{/each}
				</dd>
			{/if}
			<dt>{$t('Connu par')}</dt>
			<dd>
				{#each fiche.sources as source (source)}
					<div>{source === 'bail' ? $t('Un bail en cours') : $t('Le fichier des lots')}</div>
				{/each}
			</dd>
			{#if fiche.comptes_du_meme_nom.length}
				<dt>{$t('Compte au même nom')}</dt>
				<dd>
					{#each fiche.comptes_du_meme_nom as compte (compte.id)}
						<div><PersonneFiche personne={compte} /></div>
					{/each}
				</dd>
			{/if}
			{#if fiche.avertissement}
				<dt>{$t('À savoir')}</dt>
				<dd>{fiche.avertissement}</dd>
			{/if}
		</ChampsFiche>
	</SectionFiche>

	<SectionsLotsEtBaux {fiche} {sections} />

	<SectionFiche {sections} code="acces">
		<TableAccesFiche acces={fiche.acces} />
	</SectionFiche>
</CadreFiche>
