<!--
  **Les départs** (#4132), dans « Comptes & accès » de l'Espace CS : les comptes que plus rien ne
  rattache à la copropriété. Une personne partie est prévenue, puis son compte se ferme au jour
  que le serveur donne ; le conseil peut le garder ouvert ou le fermer plus tôt, en disant
  pourquoi. Un compte sans départ enregistré est montré, jamais fermé d'office.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import GesteCommente from '#lib/components/GesteCommente.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { basculer } from '#lib/accordeon.ts';
	import { departs as departsApi, type Depart, type EtatDepart } from '#lib/api/index.ts';
	import { fmtDate } from '#lib/date.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { onMount } from 'svelte';

	const TEINTES: Record<EtatDepart, string> = {
		a_prevenir: 'badge-gray',
		prevenu: 'badge-orange',
		non_prevenu: 'badge-red',
		garde: 'badge-blue',
		ferme: 'badge-gray',
		sans_depart: 'badge-gray',
	};

	let departs: Depart[] = [];
	let chargement = true;
	let erreur = '';
	/** Le geste ouvert dans sa carte : un seul à la fois. */
	let geste: { id: number; quoi: 'garder' | 'fermer' } | null = null;
	let ouverte: string | null = null;

	$: enCours = departs.filter((d) => d.etat !== 'ferme' && d.etat !== 'sans_depart');
	$: sansDepart = departs.filter((d) => d.etat === 'sans_depart');
	$: fermes = departs.filter((d) => d.etat === 'ferme');
	$: libelles = {
		a_prevenir: () => $t('Message à envoyer'),
		prevenu: (d) => $t('Se ferme le {date}', { date: fmtDate(d.ferme_prevu_le) }),
		non_prevenu: () => $t('Message non parti'),
		garde: () => $t('Gardé ouvert'),
		ferme: (d) => $t('Fermé le {date}', { date: fmtDate(d.ferme_le) }),
		sans_depart: () => $t('Aucun départ enregistré'),
	} satisfies Record<EtatDepart, (d: Depart) => string>;

	/** Ce qui suit le nom : la date, puis la décision du conseil s'il y en a une. */
	$: precisions = (d: Depart) =>
		[
			d.etat === 'ferme'
				? libelles.ferme(d)
				: $t('Départ le {date}', { date: fmtDate(d.depart_le) }),
			d.motif && $t('Motif : {motif}', { motif: d.motif }),
			d.decide_par,
		]
			.filter(Boolean)
			.join(SEPARATEUR.point);

	onMount(async () => {
		try {
			departs = await departsApi.lister();
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	});

	async function decider(d: Depart, quoi: 'garder' | 'fermer', motif: string) {
		departs =
			quoi === 'fermer'
				? await departsApi.fermer(d.compte_id, motif)
				: await departsApi.garder(d.compte_id, motif);
	}

	async function nePlusGarder(d: Depart) {
		await tenter(async () => {
			departs = await departsApi.nePlusGarder(d.compte_id);
		}, $t('La personne sera prévenue, puis son compte se fermera'));
	}
</script>

<section class="largeur-saisie departs">
	<h2>{$t('Départs')}</h2>
	<p class="text-muted-sm">
		{$t(
			'Après une fin de bail ou une vente enregistrée, une personne que plus rien ne rattache à la copropriété est prévenue, puis son compte se ferme.',
		)}
	</p>
	<EtatListe
		{chargement}
		{erreur}
		vide={enCours.length === 0}
		titreVide={$t('Aucun compte à fermer.')}
		compact
	>
		{#each enCours as d (d.compte_id)}
			<div class="card depart">
				<div class="ligne">
					<div class="qui">
						<strong>{d.nom_affiche}</strong>
						<span class="text-muted-sm"> {precisions(d)}</span>
						<span><Badge teinte={TEINTES[d.etat]}>{libelles[d.etat](d)}</Badge></span>
					</div>
					{#if geste?.id !== d.compte_id}
						<div class="decisions">
							{#if d.etat === 'garde'}
								<button
									type="button"
									class="btn btn-sm btn-outline"
									on:click={() => nePlusGarder(d)}
								>
									{$t('Ne plus garder ouvert')}
								</button>
							{:else}
								<button
									type="button"
									class="btn btn-sm btn-outline"
									on:click={() => (geste = { id: d.compte_id, quoi: 'garder' })}
								>
									{$t('Garder ouvert')}
								</button>
							{/if}
							<button
								type="button"
								class="btn btn-sm btn-danger"
								on:click={() => (geste = { id: d.compte_id, quoi: 'fermer' })}
							>
								{$t('Fermer maintenant')}
							</button>
						</div>
					{/if}
				</div>
				{#if geste?.id === d.compte_id}
					{@const quoi = geste.quoi}
					<GesteCommente
						question={quoi === 'fermer'
							? $t('Fermer maintenant le compte de {nom} ?')
							: $t('Garder ouvert le compte de {nom} ?')}
						gras={{ nom: d.nom_affiche }}
						champ={$t('Motif')}
						manque={$t('Écrivez un motif')}
						aide={$t('La personne peut demander ce motif au conseil syndical.')}
						requis
						danger={quoi === 'fermer'}
						libelle={quoi === 'fermer' ? $t('Fermer le compte') : $t('Garder ouvert')}
						succes={quoi === 'fermer' ? $t('Compte fermé') : $t('Compte gardé ouvert')}
						envoyer={(motif) => decider(d, quoi, motif)}
						onAnnuler={() => (geste = null)}
						onFait={() => (geste = null)}
					/>
				{/if}
			</div>
		{/each}
	</EtatListe>

	{#if sansDepart.length}
		<SectionRepliee
			titre={$t('Sans lien ni départ enregistré')}
			compte={sansDepart.length}
			ouvert={ouverte === 'sans'}
			surBascule={() => (ouverte = basculer(ouverte, 'sans'))}
			enSerie
		>
			<p class="text-muted-sm">
				{$t(
					'Ces comptes restent ouverts. Il leur manque peut-être un lot ou un bail ; si la personne est partie, enregistrez la fin du bail ou la vente.',
				)}
			</p>
			<ul class="noms">
				{#each sansDepart as d (d.compte_id)}<li>{d.nom_affiche}</li>{/each}
			</ul>
		</SectionRepliee>
	{/if}
	{#if fermes.length}
		<SectionRepliee
			titre={$t('Comptes fermés après un départ')}
			compte={fermes.length}
			ouvert={ouverte === 'fermes'}
			surBascule={() => (ouverte = basculer(ouverte, 'fermes'))}
			enSerie
		>
			<ul class="noms">
				{#each fermes as d (d.compte_id)}
					<li>
						{d.nom_affiche}{SEPARATEUR.point}{precisions(d)}
					</li>
				{/each}
			</ul>
		</SectionRepliee>
	{/if}
</section>

<style>
	.departs {
		margin-top: 2rem;
	}
	h2 {
		font-size: var(--fs-xl);
		font-weight: 600;
		margin-bottom: 0.25rem;
	}
	.departs > p {
		margin-bottom: 0.75rem;
	}
	.depart {
		margin-bottom: 0.5rem;
	}
	.ligne {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 1rem;
		flex-wrap: wrap;
	}
	.ligne:not(:last-child) {
		margin-bottom: 0.5rem;
	}
	.qui {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.decisions {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	.noms {
		margin: 0.5rem 0 0;
		padding-left: 1.25rem;
		overflow-wrap: anywhere;
	}
</style>
