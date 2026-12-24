<!--
  **Où sont ces lots** : ceux d'une personne, sous leur tableau (section « Lots et liens »), ou le
  lot d'une fiche, sous « Le bien » (#4022) : un plan
  par niveau dessiné où elle en a un, ses lots en or. Deux lots au même étage se montrent sur le
  même dessin ; un duplex, sur ses deux étages. Le plan s'ouvre sur le bâtiment entier, jamais sur
  le lot seul : c'est lui qui sert de repère (demande du 24/12/2026). Un sous-sol commun se montre
  sur la portion de ce bâtiment (#4019) : un plan par bâtiment où la personne a un lot.

  Un lot que personne n'a dessiné est nommé, avec le lien vers la coupe, qui situe tous les lots
  (spec `plan-des-lots.md`, règle 6) — juste sous le tableau, avant les plans : tout en bas, on
  cherchait son logement parmi des caves (#4022). Un plan qui n'a pas pu se lire le dit.

  Le plan entier est ouvert au conseil et à l'administration, comme les fiches : les voisins y
  portent leur numéro. Sur sa propre fiche (`soi`, #4026), une personne lit ses étages, voisins
  muets, comme dans « Mes lots » : ni fiche au toucher, ni lien vers la coupe. Son PDF porte les
  mêmes plans (`utils/plan/impression`) ; l'export d'une fiche du conseil, non (spec, §7).
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { plan as planApi, type MonLot, type NiveauATracer } from '#lib/api/index.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import NiveauSitue from '#lib/components/plan-lots/NiveauSitue.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { lienDuPlan } from '#lib/fiches.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { nommerSeuls, portionsDesLots } from '#lib/plan/portions.ts';

	type LotSitue = Pick<MonLot, 'id' | 'nom_du_lot'>;
	export let lots: LotSitue[];
	export let soi = false;

	let niveaux: NiveauATracer[] = [];
	let chargement = true;
	let erreur = '';

	$: dessines = new Set(niveaux.flatMap((n) => n.lots));
	$: nonDessines = lots.filter((l) => !dessines.has(l.id));
	$: ids = new Set(lots.map((l) => l.id));
	$: vues = niveaux.flatMap((n) => portionsDesLots(nommerSeuls(n, ids), ids));
	const situesSur = (n: NiveauATracer, siens: LotSitue[]) =>
		siens.filter((l) => n.lots.includes(l.id));

	/** Ceux du conseil : les étages de ces lots, relevés parmi tous. */
	async function niveauxDuConseil(): Promise<NiveauATracer[]> {
		const tous = await planApi.niveaux();
		const siens = tous.filter((n) => lots.some((l) => n.lots.includes(l.id)));
		return Promise.all(siens.map((n) => planApi.niveau(n.id)));
	}

	onMount(async () => {
		try {
			niveaux = await (soi ? planApi.mesNiveaux() : niveauxDuConseil());
		} catch (e) {
			erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			chargement = false;
		}
	});
</script>

<div class="plans">
	<EtatListe
		{chargement}
		{erreur}
		vide={false}
		titreErreur={$t('Impossible d’afficher le plan des lots')}
	>
		{#if nonDessines.length}
			<p class="aide a-dessiner">
				{$tn(
					'Pas encore dessiné sur le plan :',
					'Pas encore dessinés sur le plan :',
					nonDessines.length,
				)}
				{#each nonDessines as lot (lot.id)}
					{#if soi}
						<span>{lot.nom_du_lot}</span>
					{:else}
						<a href={lienDuPlan(lot.id)}>{$t('{lot} dans la coupe', { lot: lot.nom_du_lot })}</a>
					{/if}
				{/each}
			</p>
		{/if}
		{#each vues as niveau (`${niveau.id}-${niveau.batiment_id}`)}
			{@const situes = situesSur(niveau, lots)}
			<NiveauSitue
				titre={situes.map((l) => l.nom_du_lot).join(', ')}
				rang="h4"
				{niveau}
				allumes={new Set(situes.map((l) => l.id))}
				fiches={!soi}
			/>
		{/each}
	</EtatListe>
</div>

<style>
	.plans {
		margin-top: 1.25rem;
	}
	.a-dessiner {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 1rem;
		margin: 0 0 1.25rem;
	}
	.a-dessiner:last-child {
		margin-bottom: 0;
	}
</style>
