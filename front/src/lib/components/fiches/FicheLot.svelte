<!--
  **La fiche d'un lot**, telle que le conseil syndical la lit (#3780, maquette A) : le bien
  selon le règlement, puis tout ce qui s'y rattache — les personnes (comptes, et celles que
  seuls un bail ou le fichier des lots nomment), les baux, les mandats, les badges, les
  dossiers, les documents — et ce qui est « À vérifier ». Rendu PUR : la fiche arrive
  assemblée par le serveur (`routers/admin/fiches_assemblage.fiche_lot`).
-->
<script lang="ts">
	import { fiches, type FicheLot } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import CaracteristiquesLot from '#lib/components/CaracteristiquesLot.svelte';
	import ConstatsLots from '#lib/components/ConstatsLots.svelte';
	import { fmtDate } from '#lib/date.ts';
	import type { SectionDeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import CadreFiche from './CadreFiche.svelte';
	import PersonneFiche from './PersonneFiche.svelte';
	import SectionFiche from './SectionFiche.svelte';
	import TableAccesFiche from './TableAccesFiche.svelte';
	import TableAffairesFiche from './TableAffairesFiche.svelte';
	import TableBauxFiche from './TableBauxFiche.svelte';
	import TableMandatsFiche from './TableMandatsFiche.svelte';

	export let fiche: FicheLot;

	$: lot = fiche.lot;
	let sections: SectionDeFiche[];
	$: sections = [
		{ code: 'bien', titre: $t('Le bien') },
		{ code: 'personnes', titre: $t('Personnes liées'), compte: fiche.personnes.length },
		{ code: 'baux', titre: $t('Baux'), compte: fiche.baux.length },
		{ code: 'mandats', titre: $t('Mandats de gestion'), compte: fiche.mandats.length },
		{ code: 'acces', titre: $t('Badges et télécommandes'), compte: fiche.acces.length },
		{ code: 'dossiers', titre: $t('Dossiers'), compte: fiche.affaires.length },
		{ code: 'documents', titre: $t('Documents'), compte: fiche.documents.length },
		{ code: 'a-verifier', titre: $t('À vérifier'), compte: fiche.a_verifier.length },
	];
</script>

<CadreFiche
	type="lot"
	id={lot.id}
	titre={lot.nom_du_lot}
	sousTitre={[lot.batiment_nom, lot.etage_libelle_complet].filter(Boolean).join(SEPARATEUR.point)}
	urlPdf={fiches.urlPdfLot(lot.id)}
	{sections}
>
	<svelte:fragment slot="pastilles">
		<Badge teinte="badge-blue">{lot.libelle_nature}</Badge>
		{#if fiche.a_verifier.length}
			<Badge teinte="badge-orange">
				{$t('{n} à vérifier', { n: fiche.a_verifier.length })}
			</Badge>
		{/if}
	</svelte:fragment>

	<SectionFiche {sections} code="bien">
		<!--  Les tantièmes s'écrivent ICI, en clair : le renvoi de `DetailReglementLot` mène
		      au tableau des charges de « Mes lots », qui n'est pas sur cet écran. -->
		<CaracteristiquesLot
			typeComplet={lot.libelle_type_complet}
			etageLibelle={lot.etage_libelle_complet}
			superficie={lot.superficie}
			designation={{ ...lot, quotes_parts: null }}
		>
			<svelte:fragment slot="avant">
				{#if lot.batiment_nom}
					<dt>{$t('Bâtiment')}</dt>
					<dd>{lot.batiment_nom}</dd>
				{/if}
			</svelte:fragment>
			<svelte:fragment slot="apres">
				{#if lot.quotes_parts?.length}
					<dt>{$t('Tantièmes')}</dt>
					<dd>
						{#each lot.quotes_parts as q (q.cle)}
							<div>{q.libelle} : {fmtNombre(q.numerateur)} / {fmtNombre(q.denominateur)}</div>
						{/each}
					</dd>
				{/if}
			</svelte:fragment>
		</CaracteristiquesLot>
		{#if lot.explication}
			<p class="muted explication">{lot.explication}</p>
		{/if}
	</SectionFiche>

	<SectionFiche {sections} code="personnes">
		{#if fiche.personnes.length === 0}
			<p class="muted">{$t('Personne n’est rattaché à ce lot.')}</p>
		{:else}
			<div class="table-wrap">
				<table class="table">
					<thead>
						<tr>
							<th>{$t('Personne')}</th>
							<th>{$t('Lien')}</th>
							<th>{$t('Autres lots')}</th>
						</tr>
					</thead>
					<tbody>
						{#each fiche.personnes as p, i (`${p.id ?? 'sans'}-${p.lien}-${i}`)}
							<tr>
								<td><PersonneFiche personne={p} coordonnees /></td>
								<td>{p.lien_libelle}</td>
								<td>{p.autres_lots.join(', ')}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	</SectionFiche>

	<SectionFiche {sections} code="baux">
		<TableBauxFiche baux={fiche.baux} sansLot />
	</SectionFiche>

	<SectionFiche {sections} code="mandats">
		<TableMandatsFiche mandats={fiche.mandats} sansLot />
	</SectionFiche>

	<SectionFiche {sections} code="acces">
		<TableAccesFiche acces={fiche.acces} />
	</SectionFiche>

	<SectionFiche {sections} code="dossiers">
		<TableAffairesFiche affaires={fiche.affaires} sansLot />
	</SectionFiche>

	<SectionFiche {sections} code="documents">
		{#if fiche.documents.length === 0}
			<p class="muted">{$t('Aucun document rattaché.')}</p>
		{:else}
			<div class="table-wrap">
				<table class="table">
					<thead>
						<tr>
							<th>{$t('Document')}</th>
							<th>{$t('Publié le')}</th>
						</tr>
					</thead>
					<tbody>
						{#each fiche.documents as d (d.id)}
							<tr>
								<td>{d.titre}</td>
								<td>{fmtDate(d.publie_le)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	</SectionFiche>

	<SectionFiche {sections} code="a-verifier">
		<ConstatsLots constats={fiche.a_verifier} videTexte={$t('Rien à vérifier.')} />
	</SectionFiche>
</CadreFiche>

<style>
	.explication {
		margin: 0.75rem 0 0;
		font-size: var(--fs-sm);
	}
</style>
