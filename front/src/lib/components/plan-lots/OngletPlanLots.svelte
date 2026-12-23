<!--
  Espace CS › **Plan des lots** (#3855) : où se trouve chaque lot. Faute de plans scannés,
  le schéma est construit à partir de ce que la base sait de chaque lot, et RANGÉ par le
  serveur (`GET /lots/schema-coupe`) : un bâtiment par bloc, du plus haut étage au
  rez-de-chaussée ; puis les sous-sols, niveau par niveau, les places et les caves groupées
  par la circulation qui les dessert ; puis les lots que rien ne situe. L'écran ne fait que
  le rendre.

  Ce n'est pas un plan : l'ordre des cases n'est pas leur position sur le palier, et l'écran
  le dit. Réservé au conseil syndical et à l'administration, comme la fiche d'un lot vers
  laquelle chaque case mène — c'est la route qui refuse, l'onglet ne fait que ne pas s'offrir.

  `?lot=34` allume ce lot et l'amène à l'écran : c'est le lien « Voir sur le plan des lots »
  de sa fiche. La recherche, elle, allume les lots dont le numéro ou la porte répond.
-->
<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { lots as lotsApi, type CaseLotCoupe, type SchemaCoupe } from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { contientTousLesMots } from '#lib/texte.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import PlanResidenceLecture from './PlanResidenceLecture.svelte';
	import RangeeLots from './RangeeLots.svelte';

	let schema: SchemaCoupe | null = null;
	let chargement = true;
	let erreur = '';
	let recherche = '';

	$: demande = Number($lieu.url.searchParams.get('lot'));
	$: lotDemande = Number.isInteger(demande) && demande > 0 ? demande : null;

	$: tous = schema ? casesDe(schema) : [];
	$: trouves = recherche.trim()
		? tous.filter((l) => contientTousLesMots([l.numero, l.numero_usage, l.nom_du_lot], recherche))
		: [];
	$: allumes = new Set<number>([
		...trouves.map((l) => l.id),
		...(lotDemande !== null ? [lotDemande] : []),
	]);

	function casesDe(s: SchemaCoupe): CaseLotCoupe[] {
		return [
			...s.batiments.flatMap((b) => b.niveaux.flatMap((n) => n.lots)),
			...s.sous_sols.flatMap((n) => n.circulations.flatMap((g) => g.lots)),
			...s.non_situes,
		];
	}

	async function montrer(id: number) {
		await tick();
		document.getElementById(`lot-${id}`)?.scrollIntoView({ block: 'center' });
	}

	onMount(async () => {
		try {
			schema = await lotsApi.schemaCoupe();
		} catch (e) {
			erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			chargement = false;
		}
		if (lotDemande !== null) montrer(lotDemande);
	});
</script>

<PlanResidenceLecture />

<ReglagesListe>
	<ChampRecherche
		id="plan-lots-recherche"
		bind:valeur={recherche}
		placeholder={$t('214, place 12…')}
		dans={$t('numéro de lot, de porte ou de place')}
	/>
</ReglagesListe>
{#if recherche.trim() && schema}
	<p class="aide" role="status">
		{$tn('{n} lot trouvé', '{n} lots trouvés', trouves.length, { n: fmtNombre(trouves.length) })}
	</p>
{/if}
<p class="aide">
	{$t(
		'Schéma, pas à l’échelle : les cases suivent les numéros, pas leur place sur le palier. Une case ouvre la fiche du lot.',
	)}
</p>

<EtatListe
	{chargement}
	{erreur}
	vide={tous.length === 0}
	titreErreur={$t('Impossible d’afficher le plan des lots')}
	messageVide={$t('Aucun lot enregistré.')}
>
	{#if schema}
		{#each schema.batiments as batiment (batiment.id)}
			<section class="card bloc">
				<h2>{batiment.libelle}</h2>
				{#each batiment.niveaux as niveau (niveau.etage ?? 'sans-etage')}
					<RangeeLots
						intitule={niveau.libelle || $t('Étage non renseigné')}
						lots={niveau.lots}
						{allumes}
					/>
				{/each}
			</section>
		{/each}

		{#each schema.sous_sols as niveau (niveau.etage)}
			<section class="card bloc">
				<h2>{niveau.libelle}</h2>
				{#each niveau.circulations as groupe (groupe.code ?? '')}
					<RangeeLots
						intitule={groupe.libelle || $t('Sans circulation')}
						lots={groupe.lots}
						{allumes}
					/>
				{/each}
			</section>
		{/each}

		{#if schema.non_situes.length}
			<section class="card bloc">
				<h2>{$t('Non situés')}</h2>
				<p class="aide">
					{$t('Bâtiment non renseigné : la fiche du lot dit ce qui manque.')}
				</p>
				<RangeeLots lots={schema.non_situes} {allumes} />
			</section>
		{/if}
	{/if}
</EtatListe>

<style>
	.bloc {
		margin-top: 1rem;
	}
	.bloc h2 {
		margin: 0 0 0.25rem;
		font-size: var(--fs-lg);
	}
</style>
