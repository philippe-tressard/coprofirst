<!--
  L'onglet **Imports** de l'administration : un tableur, quatre sources.

  ## Pourquoi un onglet et non trois (#2062, maquette validée le 21/10/2026)

  « Import Lots », « Import TC » et « Import Vigik » occupaient trois onglets
  pour un seul geste — déposer un tableur, le rapprocher des lots. La source se
  choisit désormais en pastilles, au-dessus de l'écran d'import qui ne change
  pas : `OngletImportLots`, et `OngletImportAcces` selon son modèle.

  ## La source est une ADRESSE

  `?onglet=imports&source=vigik` ouvre l'import Vigik : le choix se copie, le
  bouton Précédent le rejoue, et les anciennes clés (`?onglet=import_tc`,
  `#lib/admin-adresses`) y mènent. Une source inconnue ouvre les lots.

  ## L'export se pose ICI, une fois pour les quatre (#4030)

  Chaque source se réexporte dans les colonnes de son import, avec ce que
  l'application sait AUJOURD'HUI. Un lien, pas un bouton : le navigateur reçoit le
  fichier seul, cookies de session compris (comme l'export du parc, `BadgesCopropriete`).
-->
<script lang="ts">
	import { lieu } from '#lib/lieu.svelte.ts';
	import { goto } from '$app/navigation';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import ChargementDiffere from '#lib/components/ChargementDiffere.svelte';
	import { acces, etatDescriptif, lots } from '#lib/api/index.ts';
	import { IMPORT_TELECOMMANDES, IMPORT_VIGIK } from '#lib/imports-acces.ts';
	import { t } from '#lib/i18n/index.ts';

	let SOURCES: { val: string; label: string; urlExport: string }[];
	$: SOURCES = [
		{ val: 'lots', label: $t('Lots'), urlExport: lots.urlExportImport() },
		{
			val: 'telecommandes',
			label: $t('Télécommandes'),
			urlExport: acces.urlExportImport('telecommande'),
		},
		{ val: 'vigik', label: $t('Vigik'), urlExport: acces.urlExportImport('vigik') },
		//  L'état descriptif du RÈGLEMENT (#2213) : ce qu'est chaque lot — nature,
		//  circulation qui le dessert, tantièmes —, rapproché des lots par leur numéro.
		{
			val: 'etat-descriptif',
			label: $t('État descriptif'),
			urlExport: etatDescriptif.urlExportImport(),
		},
	];

	$: demandee = $lieu.url.searchParams.get('source') ?? '';
	$: courante = SOURCES.some((s) => s.val === demandee) ? demandee : 'lots';
	$: urlExport = SOURCES.find((s) => s.val === courante)?.urlExport;
	$: badges = courante === 'vigik' || courante === 'telecommandes';
	let choisie = '';
	//  L'adresse fait foi : un Précédent la change, la pastille suit.
	$: choisie = courante;
	//  Une pastille choisie change l'adresse — jamais l'inverse en boucle : la
	//  ligne du dessus ne dépend que de l'adresse.
	$: if (choisie && choisie !== courante) {
		const params = new URLSearchParams($lieu.url.search);
		params.set('source', choisie);
		goto(`${$lieu.url.pathname}?${params.toString()}`, { reset: false });
	}
</script>

<ChoixPastilles
	options={SOURCES}
	bind:valeur={choisie}
	tous={false}
	radio="source-import"
	libelle={$t('Source')}
	libelleVisible
	defilante={false}
/>

<div class="export">
	<a class="btn btn-outline" href={urlExport} download>{$t("⬇️ Exporter au format d'import")}</a>
	<p class="aide">
		{$t("Ce que l'application sait aujourd'hui, dans les colonnes que l'import relit.")}
		{#if badges}
			{$t("Les badges perdus n'y sont pas : le format n'a pas de colonne pour le dire.")}
		{/if}
		{#if courante === 'telecommandes'}
			{$t("Une télécommande n'y dit pas sa place, seulement son copropriétaire.")}
		{/if}
	</p>
</div>

{#if courante === 'lots'}
	<ChargementDiffere charger={() => import('#lib/components/OngletImportLots.svelte')}>
		{#snippet contenu(OngletImportLots)}
			<OngletImportLots />
		{/snippet}
	</ChargementDiffere>
{:else if courante === 'etat-descriptif'}
	<ChargementDiffere charger={() => import('#lib/components/OngletImportEtatDescriptif.svelte')}>
		{#snippet contenu(OngletImportEtatDescriptif)}
			<OngletImportEtatDescriptif />
		{/snippet}
	</ChargementDiffere>
{:else}
	{#key courante}
		<ChargementDiffere charger={() => import('#lib/components/OngletImportAcces.svelte')}>
			{#snippet contenu(OngletImportAcces)}
				<OngletImportAcces modele={courante === 'vigik' ? IMPORT_VIGIK : IMPORT_TELECOMMANDES} />
			{/snippet}
		</ChargementDiffere>
	{/key}
{/if}

<style>
	.export {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
		margin-bottom: 1rem;
	}
	.export .aide {
		flex: 1 1 16rem;
		margin: 0;
	}
</style>
