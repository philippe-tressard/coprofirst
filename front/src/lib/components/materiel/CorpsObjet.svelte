<!--
  Le corps DÉPLIÉ d'une clé, d'un matériel ou d'un consommable (#4362, #4415) — ce qu'ouvre
  aussi le QR code de son étiquette : qui l'a, ce qui reste à sa place, et tous les gestes.

  Un seul formulaire ouvert à la fois : confier, changer la date d'un retour, réapprovisionner.
  Un stock ne se confie pas et n'a pas d'historique : personne n'en est le détenteur.
-->
<script lang="ts">
	import { materiel as materielApi, type Detention, type ObjetCommun } from '#lib/api/index.ts';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import IconeAttente from '#lib/components/IconeAttente.svelte';
	import PiecesJointes from '#lib/components/PiecesJointes.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { lienNouvelleAffaire } from '#lib/formulaire-affaire.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { estStock, lemien, ouSeRange, retourPropose } from '#lib/materiel.ts';
	import type { GestesObjet } from '#lib/materiel-gestes.ts';
	import { ouverturePdf } from '#lib/ouverture-pdf.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import ChampRetour from './ChampRetour.svelte';
	import FormulaireConfier from './FormulaireConfier.svelte';
	import FormulaireStock from './FormulaireStock.svelte';
	import HistoriqueObjet from './HistoriqueObjet.svelte';
	import LigneDetention from './LigneDetention.svelte';

	export let objet: ObjetCommun;
	export let gestes: GestesObjet;

	const { enCours } = gestes;
	const pdf = ouverturePdf();

	/** Le formulaire ouvert, et l'exemplaire qu'il vise — `null` : un de ceux à leur place. */
	let geste: { quoi: 'confier' | 'date' | 'stock'; de: Detention | null } | null = null;
	let jour = '';
	let permanent = false;

	const fermer = () => (geste = null);

	function ouvrirDate(d: Detention) {
		permanent = d.retour_prevu === null;
		jour = d.retour_prevu && !d.en_retard ? d.retour_prevu : retourPropose();
		geste = { quoi: 'date', de: d };
	}

	async function changerDate(d: Detention) {
		if (await gestes.changerRetour(objet, d, permanent ? null : jour)) fermer();
	}

	$: fige = $enCours !== null;
	$: stock = estStock(objet);
	//  L'action primaire de la carte : rendre le mien, sinon prendre, sinon le retour du premier.
	$: mien = lemien(objet);
	$: principale = mien ?? (objet.disponibles > 0 ? undefined : objet.sorties[0]);
	$: etiquette = materielApi.urlEtiquettes({ objetId: objet.id });
	$: d = objet.derniere;
</script>

{#each objet.sorties as sortie (sortie.id)}
	<LigneDetention
		{objet}
		detention={sortie}
		{gestes}
		principal={sortie === principale}
		onConfier={() => (geste = { quoi: 'confier', de: sortie })}
		onDate={() => ouvrirDate(sortie)}
	/>
	{#if geste?.de?.id === sortie.id}
		{#if geste.quoi === 'confier'}
			<FormulaireConfier
				{objet}
				de={sortie}
				enCours={fige}
				onAnnuler={fermer}
				onConfier={async (remise) => (await gestes.confier(objet, remise)) && fermer()}
			/>
		{:else}
			<GesteEnPlace
				enCours={fige}
				desactive={!permanent && !jour}
				onAnnuler={fermer}
				onValider={() => changerDate(sortie)}
			>
				<ChampRetour id="date-{sortie.id}" bind:jour bind:permanent />
			</GesteEnPlace>
		{/if}
	{/if}
{/each}

<div class="place">
	<div>
		📍 {ouSeRange(objet)}
		{#if stock}{SEPARATEUR.point}{$t('{n} en stock', {
				n: fmtNombre(objet.quantite),
			})}{:else if objet.quantite > 1}{SEPARATEUR.point}{$t('{n} sur {total} à sa place', {
				n: fmtNombre(objet.disponibles),
				total: fmtNombre(objet.quantite),
			})}{/if}
	</div>
	<div class="text-muted-sm">
		{objet.vu_le
			? objet.vu_par_nom
				? $t('Vu le {date} par {nom}', { date: fmtDate(objet.vu_le), nom: objet.vu_par_nom })
				: $t('Vu le {date}', { date: fmtDate(objet.vu_le) })
			: $t('Ajouté le {date}', { date: fmtDate(objet.cree_le) })}
		{#if d}{SEPARATEUR.point}{$t('dernière personne : {nom}, {date}', {
				nom: d.nom,
				date: fmtDate(d.rendu_le),
			})}{/if}
	</div>
	{#if !objet.archivee}
		<div class="gestes">
			{#if stock}
				{#if objet.disponibles > 0}
					<button
						type="button"
						class="btn btn-sm btn-primary"
						disabled={fige}
						on:click={() => gestes.consommer(objet)}
					>
						{$t('J’en prends')}
					</button>
				{/if}
				<button
					type="button"
					class="btn btn-sm"
					class:btn-primary={objet.disponibles === 0}
					class:btn-outline={objet.disponibles > 0}
					disabled={fige}
					on:click={() => (geste = { quoi: 'stock', de: null })}
				>
					{$t('Réapprovisionner')}
				</button>
			{:else if objet.disponibles > 0}
				<button
					type="button"
					class="btn btn-sm"
					class:btn-primary={!mien}
					class:btn-outline={mien}
					disabled={fige}
					on:click={() => gestes.prendre(objet)}
				>
					{$t('Je prends')}
				</button>
				<button
					type="button"
					class="btn btn-sm btn-outline"
					disabled={fige}
					on:click={() => (geste = { quoi: 'confier', de: null })}
				>
					{$t('Confier à…')}
				</button>
			{/if}
			{#if objet.disponibles > 0}
				<button
					type="button"
					class="btn btn-sm btn-outline"
					disabled={fige}
					on:click={() => gestes.vu(objet)}
				>
					{$t('Vu')}
				</button>
			{/if}
			{#if objet.disponibles > 0 && !stock}
				<button
					type="button"
					class="btn btn-sm btn-outline"
					disabled={fige}
					on:click={() => gestes.perdre(objet)}
				>
					{$t('Introuvable')}
				</button>
			{/if}
			{#if objet.perdus > 0}
				<button
					type="button"
					class="btn btn-sm btn-outline"
					disabled={fige}
					on:click={() => gestes.retrouver(objet)}
				>
					{$t('Retrouvé')}
				</button>
			{/if}
			<!--  Une clé ne tombe pas en panne : c'est la serrure, et c'est un dossier. -->
			{#if objet.nature === 'materiel' || objet.en_panne}
				<button
					type="button"
					class="btn btn-sm btn-outline"
					disabled={fige}
					on:click={() => gestes.panne(objet, !objet.en_panne)}
				>
					{objet.en_panne ? $t('Réparé') : $t('En panne')}
				</button>
			{/if}
			{#if objet.en_panne}
				<a class="btn btn-sm btn-outline" href={lienNouvelleAffaire('panne')}>
					{$t('Ouvrir un dossier')}
				</a>
			{/if}
		</div>
	{/if}
	{#if geste?.quoi === 'stock'}
		<FormulaireStock
			{objet}
			enCours={fige}
			onAnnuler={fermer}
			onAjouter={async (nombre) => (await gestes.reapprovisionner(objet, nombre)) && fermer()}
		/>
	{:else if geste?.quoi === 'confier' && !geste.de}
		<FormulaireConfier
			{objet}
			enCours={fige}
			onAnnuler={fermer}
			onConfier={async (remise) => (await gestes.confier(objet, remise)) && fermer()}
		/>
	{/if}
	{#if objet.perdus > 0}
		<p class="perdus">
			{$tn('{n} exemplaire perdu', '{n} exemplaires perdus', objet.perdus, {
				n: fmtNombre(objet.perdus),
			})}
		</p>
	{/if}
</div>

{#if objet.note}<p class="note">{objet.note}</p>{/if}
<PiecesJointes urls={objet.photos_urls} />

{#if !stock}<HistoriqueObjet objetId={objet.id} />{/if}
{#if !objet.archivee}
	<p class="etiquette">
		<a href={etiquette} aria-busy={$pdf.has(etiquette)} on:click={(e) => pdf.suivre(e, etiquette)}>
			<IconeAttente enCours={$pdf.has(etiquette)}>🏷️</IconeAttente>
			{$t('Imprimer son étiquette (PDF)')}
		</a>
	</p>
{/if}

<style>
	.place {
		padding: 0.6rem 0;
		overflow-wrap: anywhere;
	}
	.gestes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin: 0.5rem 0;
	}
	.perdus {
		margin: 0.3rem 0;
		color: var(--color-danger);
	}
	.note {
		margin: 0.3rem 0 0.6rem;
		white-space: pre-line;
		overflow-wrap: anywhere;
	}
	.etiquette {
		margin: 0.6rem 0 0;
	}
</style>
