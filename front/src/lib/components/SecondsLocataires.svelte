<!--
  **Deux locataires sur un même lot** (#4323), dans « Comptes & accès » de l'Espace CS : du même
  foyer, ou l'un à la place de l'autre. Le serveur dit l'hypothèse et sur quoi elle porte ; le
  conseil la confirme, ou enregistre le départ de celui qui est parti. Un même foyer reconnu se
  range sous un bandeau : son départ, à lui aussi, peut s'enregistrer plus tard.
  Se tait quand aucun lot n'a deux locataires.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import {
		locataires as locatairesApi,
		type HypotheseLocataire,
		type LocataireDuLot,
		type SecondLocataire,
	} from '#lib/api/index.ts';
	import { fmtDate, jourIso } from '#lib/date.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { onMount } from 'svelte';

	const TEINTES: Record<HypotheseLocataire, string> = {
		meme_foyer: 'badge-green',
		remplacement: 'badge-orange',
		a_confirmer: 'badge-gray',
	};

	/** Un départ vient d'être enregistré : la page relit ses « Départs ». */
	export let onDepart: () => void;

	let cas: SecondLocataire[] = [];
	let erreur = '';
	let enCours = false;
	/** Le départ en cours de saisie : un seul à la fois. */
	let depart: { cle: string; parti: string; jour: string } | null = null;

	const cle = (c: SecondLocataire) => `${c.ancien.ref} ${c.nouveau.ref}`;

	$: aDecider = cas.filter((c) => c.a_decider);
	$: foyers = cas.filter((c) => !c.a_decider);
	$: libelles = {
		meme_foyer: $t('Même foyer'),
		remplacement: $t('Remplacement probable'),
		a_confirmer: $t('À confirmer'),
	} satisfies Record<HypotheseLocataire, string>;

	/** Ce qui suit un nom : son arrivée si on la connaît, et son compte. */
	$: situe = (l: LocataireDuLot) =>
		[
			l.arrive_le && $t('arrivée le {date}', { date: fmtDate(l.arrive_le) }),
			l.inscrit_le
				? $t('compte créé le {date}', { date: fmtDate(l.inscrit_le) })
				: $t('sans compte'),
			l.a_valider && $t('compte à valider'),
		]
			.filter(Boolean)
			.join(SEPARATEUR.point);
	$: lieu = (c: SecondLocataire) =>
		[
			c.lots.join(', '),
			c.proprietaire && $t('Propriétaire : {nom}', { nom: c.proprietaire }),
			c.decide_le &&
				$t('confirmé le {date} par {nom}', {
					date: fmtDate(c.decide_le),
					nom: c.decide_par ?? $t('Conseil syndical'),
				}),
		]
			.filter(Boolean)
			.join(SEPARATEUR.point);

	onMount(async () => {
		try {
			cas = await locatairesApi.seconds();
		} catch (e) {
			erreur = messageErreur(e);
		}
	});

	/** Un refus veut souvent dire que la situation a changé : la liste se relit. */
	async function geste(action: () => Promise<SecondLocataire[]>, succes: string) {
		enCours = true;
		const fait = await tenter(async () => {
			cas = await action();
		}, succes);
		if (fait) depart = null;
		else cas = await locatairesApi.seconds().catch(() => cas);
		enCours = false;
		return fait;
	}

	async function enregistrerDepart(c: SecondLocataire, parti: string, jour: string) {
		if (await geste(() => locatairesApi.depart(c, parti, jour), $t('Départ enregistré')))
			onDepart();
	}

	const ouvrirDepart = (c: SecondLocataire) =>
		(depart = { cle: cle(c), parti: c.ancien.ref, jour: jourIso() });
</script>

{#snippet carte(c: SecondLocataire)}
	<div class="card carte-decision">
		<div class="ligne">
			<div class="qui">
				<span class="text-muted-sm">{lieu(c)}</span>
				{#each [c.ancien, c.nouveau] as l (l.ref)}
					<span>
						<strong>{l.nom_affiche}</strong>
						<span class="text-muted-sm">{SEPARATEUR.point}{situe(l)}</span>
					</span>
				{/each}
				<span><Badge teinte={TEINTES[c.hypothese]}>{libelles[c.hypothese]}</Badge></span>
			</div>
			{#if c.nouveau.a_valider}
				<p class="text-muted-sm">{$t('Validez d’abord son compte, plus haut.')}</p>
			{:else if depart?.cle !== cle(c)}
				<div class="decisions">
					{#if c.a_decider}
						<button
							type="button"
							class="btn btn-sm btn-outline"
							disabled={enCours}
							on:click={() => geste(() => locatairesApi.memeFoyer(c), $t('Même foyer enregistré'))}
						>
							{$t('Même foyer')}
						</button>
					{/if}
					<button
						type="button"
						class="btn btn-sm btn-outline"
						disabled={enCours}
						on:click={() => ouvrirDepart(c)}
					>
						{$t('Enregistrer un départ')}
					</button>
				</div>
			{/if}
		</div>
		{#if depart?.cle === cle(c)}
			{@const { parti, jour } = depart}
			{@const possibles = [c.ancien, c.nouveau].filter((l) => l.lots.length)}
			<GesteEnPlace
				{enCours}
				danger
				libelle={$t('Enregistrer le départ')}
				onAnnuler={() => (depart = null)}
				onValider={() => enregistrerDepart(c, parti, jour)}
			>
				<ChoixPastilles
					options={possibles.map((l) => ({ val: l.ref, label: l.nom_affiche }))}
					bind:valeur={depart.parti}
					tous={false}
					libelle={$t('Qui est parti ?')}
					libelleVisible
					defilante={false}
					radio="parti"
				/>
				<label class="field champ-moyen">
					{$t('Date du départ')}
					<input type="date" max={jourIso()} bind:value={depart.jour} />
				</label>
				<p class="text-muted-sm">
					{$t(
						'Lots rendus : {lots}. Les badges de ces lots passent à l’autre locataire. Si la personne partie a un compte et plus aucun lot, elle passe dans les Départs.',
						{ lots: possibles.find((l) => l.ref === parti)?.lots.join(', ') ?? '' },
					)}
				</p>
			</GesteEnPlace>
		{/if}
	</div>
{/snippet}

{#if erreur}
	<p class="text-muted-md" role="alert">{erreur}</p>
{:else if cas.length}
	<section class="largeur-saisie section-decisions">
		<h2>{$t('Deux locataires sur un même lot')}</h2>
		<p class="text-muted-sm">
			{$t(
				'Une même famille, ou un nouveau locataire dont le prédécesseur est resté enregistré : dites lequel des deux.',
			)}
		</p>
		{#each aDecider as c (cle(c))}{@render carte(c)}{:else}
			<p class="text-muted-sm">{$t('Rien à confirmer.')}</p>
		{/each}
		{#if foyers.length}
			<SectionRepliee titre={$t('Mêmes foyers')} compte={foyers.length}>
				{#each foyers as c (cle(c))}{@render carte(c)}{/each}
			</SectionRepliee>
		{/if}
	</section>
{/if}
