<!--
  **Ce que loue le locataire** — trois questions, d'après le fichier des lots.

  ## Pourquoi (signalé à l'écran le 04/10/2026)

  Un locataire dont le propriétaire n'a pas de compte n'était rattaché à rien :
  l'écran lui disait d'attendre que son propriétaire le fasse. Le fichier des lots
  du syndic connaît pourtant les lots de ce propriétaire. Arbitré : le locataire
  répond — appartement, cave, parking —, et chaque « Oui » le rattache tout de
  suite, avec tous les badges du lot (Vigik de l'appartement, télécommandes du
  parking) — sauf un lot déjà loué ou promis, qui attend l'accord du conseil, ou celui que le
  précédent n'a pas encore quitté : la réponse du serveur nomme les uns et les autres (#4482), et
  l'écran n'en déduit rien. Ce qui borne ce geste vit côté serveur
  (`api/app/utils/rattachement_locataire.py`) : l'écran ne propose que ce que
  le serveur propose, et le serveur refuse tout autre lot.

  Une question sans lot à proposer ne se pose pas ; sans aucune, le composant
  rend le message d'attente d'avant.

  `complement` : il a déjà un logement, que le conseil vient de lui confirmer ; ce qu'il a demandé
  avec se redemande ici, sous un bandeau plié. Sans rien à proposer — presque toujours —, rien.
-->
<script lang="ts">
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import ChargementPartiel from '#lib/components/ChargementPartiel.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import {
		lots as lotsApi,
		type LotPropose,
		type PropositionsLocation,
		type ReponseLocation,
	} from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { onMount } from 'svelte';
	import { lotSitue } from '#lib/nom-lot.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	/** Appelé une fois le locataire rattaché : la page relit ses lots, et le bouton l'attend. */
	export let onRattache: () => void | Promise<void> = () => {};
	export let complement = false;

	type Nature = 'appartement' | 'cave' | 'parking';

	$: OUI_NON = [
		{ val: 'oui', label: $t('Oui') },
		{ val: 'non', label: $t('Non') },
	];

	let propositions: PropositionsLocation | null = null;
	let chargement = true;
	let erreur = '';
	let enCours = false;

	/** La réponse à chaque question : `''` tant qu'il n'y en a pas. */
	let reponses: Record<Nature, string> = { appartement: '', cave: '', parking: '' };
	/** L'appartement retenu, quand il y en a plusieurs. */
	let appartementChoisi = '';
	/** Les caves et parkings retenus — tous par défaut, on décoche. */
	let coches: Record<number, boolean> = {};

	onMount(async () => {
		try {
			propositions = await lotsApi.propositionsLocation();
			for (const l of [...propositions.cave, ...propositions.parking]) coches[l.id] = true;
		} catch (e) {
			erreur = messageErreur(e, $t('Impossible de lire les lots de votre propriétaire'));
		} finally {
			chargement = false;
		}
	});

	$: proposes = (n: Nature): LotPropose[] => propositions?.[n] ?? [];
	$: questions = (['appartement', 'cave', 'parking'] as Nature[]).filter(
		(n) => proposes(n).length > 0,
	);
	$: appartements = proposes('appartement');

	/** « 2 badges Vigik · 1 télécommande » — ce que le « Oui » remet. */
	function libelleAcces(l: LotPropose): string {
		const vigik = l.acces.vigik ?? 0;
		const tc = l.acces.telecommande ?? 0;
		return [
			vigik ? $tn('{n} badge Vigik', '{n} badges Vigik', vigik) : '',
			tc ? $tn('{n} télécommande', '{n} télécommandes', tc) : '',
		]
			.filter(Boolean)
			.join(' · ');
	}

	function question(n: Nature): string {
		if (n === 'appartement') {
			return appartements.length === 1
				? $t('Résidez-vous dans ce logement : {lot} ?', {
						lot: lotSitue(appartements[0].batiment_situation, appartements[0].nom_du_lot),
					})
				: $t('Résidez-vous dans l’un de ces appartements ?');
		}
		return n === 'cave'
			? $t('Votre location comprend-elle une cave ?')
			: $t('Votre location comprend-elle une place de parking ?');
	}

	/** Les lots que les réponses désignent. */
	$: retenus = [
		...(reponses.appartement === 'oui'
			? appartements.length === 1
				? appartements
				: appartements.filter((l) => String(l.id) === appartementChoisi)
			: []),
		...(reponses.cave === 'oui' ? proposes('cave').filter((l) => coches[l.id]) : []),
		...(reponses.parking === 'oui' ? proposes('parking').filter((l) => coches[l.id]) : []),
	];
	$: complet =
		questions.every((n) => reponses[n] !== '') &&
		!(reponses.appartement === 'oui' && appartements.length > 1 && !appartementChoisi);

	function direLaReponse({ rattaches = [], a_l_entree = [], en_attente = [] }: ReponseLocation) {
		if (a_l_entree.length === 0 && en_attente.length === 0) {
			toast('success', $t('Vos lots et leurs badges vous sont rattachés'));
			return;
		}
		//  Rien d'autre à l'écran ne dit ce qui attend : l'avis reste jusqu'à ce qu'on le ferme.
		const phrases = [
			rattaches.length > 0 && $t('Rattaché : {lots}.', { lots: rattaches.join(', ') }),
			a_l_entree.length > 0 &&
				$t('À votre entrée dans les lieux : {lots}.', { lots: a_l_entree.join(', ') }),
			en_attente.length > 0 &&
				$t('En attente du conseil syndical : {attente}.', { attente: en_attente.join(', ') }),
		];
		toast('warning', phrases.filter(Boolean).join(' '));
	}

	async function enregistrer() {
		enCours = true;
		try {
			direLaReponse(await lotsApi.declarerLocation(retenus.map((l) => l.id)));
			//  Il a répondu : le serveur n'a plus rien à lui proposer.
			if (complement) propositions = null;
			await onRattache();
		} catch (e) {
			toast('error', messageErreur(e, $t('Impossible d’enregistrer vos réponses')));
		} finally {
			enCours = false;
		}
	}
</script>

{#if complement}
	<ChargementPartiel {erreur} />
	{#if questions.length > 0}
		<SectionRepliee titre={$t('Louez-vous un autre lot à ce propriétaire ?')}>
			{@render formulaire()}
		</SectionRepliee>
	{/if}
{:else}
	<EtatListe compact {chargement} {erreur}>
		{#if questions.length === 0}
			<div class="empty-state">
				<h3>{$t('Aucun bail actif')}</h3>
				<p>
					<PhraseBalisee
						phrase={$t(
							'Votre propriétaire doit vous rattacher depuis la section {section} de son espace.',
						)}
						gras={{ section: $t('Gestion locative') }}
					/>
				</p>
			</div>
		{:else}
			<div class="lots-section-label">🏠 {$t('Votre location')}</div>
			{@render formulaire()}
		{/if}
	</EtatListe>
{/if}

{#snippet formulaire()}
	<form class="card largeur-saisie questions" on:submit|preventDefault={enregistrer}>
		<p class="aide">
			{propositions?.proprietaire
				? $t(
						'D’après le fichier des lots du syndic, voici les lots de votre propriétaire ({proprietaire}).',
						{ proprietaire: propositions.proprietaire },
					)
				: $t('D’après le fichier des lots du syndic, voici les lots de votre propriétaire.')}
			{$t('Chaque « Oui » vous rattache au lot et vous remet ses badges.')}
			{$t('Un lot déjà loué ou promis attend l’accord du conseil syndical.')}
		</p>
		{#each questions as n (n)}
			<ChoixPastilles
				options={OUI_NON}
				bind:valeur={reponses[n]}
				tous={false}
				radio={`location-${n}`}
				libelle={question(n)}
				libelleVisible
				requis
				defilante={false}
			/>
			{#if reponses[n] === 'oui'}
				{#if n === 'appartement' && appartements.length > 1}
					<ChoixPastilles
						options={appartements.map((l) => ({
							val: String(l.id),
							label: lotSitue(l.batiment_situation, l.nom_du_lot),
						}))}
						bind:valeur={appartementChoisi}
						tous={false}
						radio="location-appartement-choisi"
						libelle={$t('Lequel ?')}
						libelleVisible
						requis
						defilante={false}
					/>
				{:else if n !== 'appartement'}
					<div class="lots-coches">
						{#each proposes(n) as l (l.id)}
							<label class="checkbox-field">
								<input type="checkbox" bind:checked={coches[l.id]} />
								<span>{lotSitue(l.batiment_situation, l.nom_du_lot)}</span>
								{#if libelleAcces(l)}<span class="acces">{libelleAcces(l)}</span>{/if}
							</label>
						{/each}
					</div>
				{/if}
				{#if n === 'appartement' && appartements.length === 1 && libelleAcces(appartements[0])}
					<p class="aide">
						{$t('Vous recevrez : {acces}.', { acces: libelleAcces(appartements[0]) })}
					</p>
				{/if}
			{/if}
		{/each}
		<div class="form-actions">
			<button
				type="submit"
				class="btn btn-primary"
				disabled={enCours || !complet || retenus.length === 0}
			>
				{enCours ? $t('Enregistrement…') : $t('Enregistrer')}
			</button>
		</div>
		{#if complet && retenus.length === 0}
			<p class="aide">{$t('Aucun lot n’est retenu : rien ne sera rattaché.')}</p>
		{/if}
	</form>
{/snippet}

<style>
	/*  Une question, sa phrase d'aide et ses cases forment un bloc : l'écart les
	    sépare du bloc suivant, sinon « Vous recevrez… » collait à la question d'après. */
	.questions {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}
	.lots-coches {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
		margin-bottom: 1rem;
	}
	.acces {
		color: var(--color-text-muted);
		font-size: var(--fs-sm);
	}
</style>
