<!--
  Espace CS › **Plan des lots** (#3855, #3931) : où se trouve chaque lot, en deux vues.

  - **Plan** : les niveaux dessinés à l'échelle par l'administration (Admin › Lots) ;
  - **Coupe** : le schéma construit à partir de ce que la base sait de chaque lot, qui existe
    toujours. Tant qu'aucun niveau n'est dessiné, c'est la seule vue, sous le contour de la
    résidence s'il est connu.

  La vue est une adresse (`?vue=plan|coupe`). Sans elle : le plan s'il existe — la coupe pour un
  lot demandé (`?lot=34`, « Voir sur le plan des lots » de sa fiche) que personne n'a dessiné.
  La recherche allume, dans les deux vues, les lots dont le numéro ou la porte répond.

  Réservé au conseil syndical et à l'administration, comme la fiche d'un lot : c'est la route
  qui refuse, l'onglet ne fait que ne pas s'offrir.
-->
<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { goto } from '$app/navigation';
	import {
		lots as lotsApi,
		plan as planApi,
		type CaseLotCoupe,
		type NiveauResume,
		type SchemaCoupe,
	} from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { contientTousLesMots } from '#lib/texte.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import CoupeLots from './CoupeLots.svelte';
	import PlanNiveaux from './PlanNiveaux.svelte';
	import PlanResidenceLecture from './PlanResidenceLecture.svelte';

	let schema: SchemaCoupe | null = null;
	let niveaux: NiveauResume[] = [];
	let chargement = true;
	let erreur = '';
	let recherche = '';

	$: demande = Number($lieu.url.searchParams.get('lot'));
	$: lotDemande = Number.isInteger(demande) && demande > 0 ? demande : null;

	$: dessines = new Set(niveaux.flatMap((n) => n.lots));
	$: vue = vueDe($lieu.url.searchParams.get('vue'), niveaux, dessines, lotDemande);

	//  La pastille suit l'adresse ; un clic sur elle change l'adresse.
	let choix: string;
	$: choix = vue;
	$: choisirVue(choix);

	$: tous = schema ? casesDe(schema) : [];
	$: trouves = recherche.trim()
		? tous.filter((l) => contientTousLesMots([l.numero, l.numero_usage, l.nom_du_lot], recherche))
		: [];
	$: idsTrouves = new Set(trouves.map((l) => l.id));
	$: allumes = new Set([...idsTrouves, ...(lotDemande !== null ? [lotDemande] : [])]);
	$: horsPlan = trouves.filter((l) => !dessines.has(l.id)).length;

	function vueDe(
		demandee: string | null,
		n: NiveauResume[],
		places: Set<number>,
		lotId: number | null,
	): 'plan' | 'coupe' {
		if (!n.length || demandee === 'coupe') return 'coupe';
		if (demandee === 'plan') return 'plan';
		return lotId !== null && !places.has(lotId) ? 'coupe' : 'plan';
	}

	function choisirVue(v: string) {
		if (v === vue) return;
		const params = new URLSearchParams($lieu.url.searchParams.toString());
		params.set('vue', v);
		goto(`${$lieu.url.pathname}?${params}`, { reset: false, replace: true });
	}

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
			[schema, niveaux] = await Promise.all([lotsApi.schemaCoupe(), planApi.niveaux()]);
		} catch (e) {
			erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			chargement = false;
		}
		if (lotDemande !== null) montrer(lotDemande);
	});
</script>

{#if !chargement && !niveaux.length}
	<PlanResidenceLecture />
{/if}

<ReglagesListe>
	{#if niveaux.length}
		<ChoixPastilles
			options={[
				{ val: 'plan', label: $t('Plan') },
				{ val: 'coupe', label: $t('Coupe') },
			]}
			bind:valeur={choix}
			tous={false}
			libelle={$t('Vue')}
			libelleDevant
		/>
	{/if}
	<ChampRecherche
		id="plan-lots-recherche"
		bind:valeur={recherche}
		placeholder={$t('214, parking 12…')}
		dans={$t('numéro de lot, de porte ou de place')}
	/>
</ReglagesListe>
{#if recherche.trim() && schema}
	<p class="aide trouves" role="status">
		{$tn('{n} lot trouvé', '{n} lots trouvés', trouves.length, { n: fmtNombre(trouves.length) })}
		{#if vue === 'plan' && horsPlan}
			{$tn(
				'dont {n} pas encore dessiné : il est dans la coupe.',
				'dont {n} pas encore dessinés : ils sont dans la coupe.',
				horsPlan,
				{ n: fmtNombre(horsPlan) },
			)}
		{/if}
	</p>
{/if}

<EtatListe
	{chargement}
	{erreur}
	vide={tous.length === 0}
	titreErreur={$t('Impossible d’afficher le plan des lots')}
	messageVide={$t('Aucun lot enregistré.')}
>
	{#if vue === 'plan'}
		<PlanNiveaux {niveaux} allumes={idsTrouves} viser={lotDemande} />
	{:else if schema}
		<CoupeLots {schema} {allumes} />
	{/if}
</EtatListe>

<style>
	.trouves {
		margin-bottom: 0.8rem;
	}
</style>
