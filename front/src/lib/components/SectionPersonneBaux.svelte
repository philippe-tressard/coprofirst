<!--
  **Un locataire dans la liste des baux** (#4364) : le bandeau qui plie sa section — son nom,
  son bailleur, l'état de son bail —, et dedans de quoi le joindre, puis un bloc par lot.
  Sorti d'`OngletGestionLocative`, qui garde la liste : la recherche, la section ouverte, la
  création et la suppression d'un bail.

  Deux accordéons emboîtés, un seul bloc ouvert dans chacun (`#lib/accordeon`, règle 17) : la
  section ouverte est tenue par la liste, le lot ouvert par la personne. Un lot unique est
  ouvert d'avance.

  ⚠️ Replié n'est pas détruit : le commentaire ou l'objet qu'on saisissait est encore là quand
  on rouvre. Seule la fin d'un bail se referme — un geste irréversible ne reste pas armé hors
  de vue.
-->
<script lang="ts">
	import BadgesDuBail from '#lib/components/BadgesDuBail.svelte';
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import BlocBail from '#lib/components/BlocBail.svelte';
	import EntetePersonneBail from '#lib/components/EntetePersonneBail.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { accesDuBailleur, accesDuConseil, peutConfier } from '#lib/acces-bail.ts';
	import type { badgesDesBaux } from '#lib/acces-bail.ts';
	import { basculer, enVueApresRendu, ouvertOuSeul } from '#lib/accordeon.ts';
	import type { Bail, ObjetRemis } from '#lib/api/index.ts';
	import {
		accueillie,
		bailEnCours,
		gestesBail,
		nomLocataire,
		type GroupeDeBaux,
	} from '#lib/bail.ts';
	import { bailleursDe, phraseBailleur } from '#lib/baux-en-liste.ts';
	import { fmtDateShort, jourIso } from '#lib/date.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { remplacerParId } from '#lib/utils.ts';

	export let groupe: GroupeDeBaux<Bail>;
	/**  Tous les baux de l'écran — LIÉS : chaque geste d'ici les met à jour. */
	export let baux: Bail[];
	export let conseil = false;
	export let ouvert = false;
	export let surBascule: () => void;
	/**  Le nom situé de chaque lot (`lieuxDesLots`). */
	export let lieux: ReadonlyMap<number, string>;
	export let badges: ReturnType<typeof badgesDesBaux>;
	export let lireBaux: () => Promise<Bail[]> | null;
	export let ouvrirEditionLocataire: (bail: Bail) => void;
	export let ouvrirAccesBail: (bail: Bail) => void;
	export let supprimer: (bail: Bail) => void;

	let racine: HTMLElement;
	let lotChoisi: number | null | undefined = undefined;
	let bailATerminer: Bail | null = null;
	let dateSortie = '';

	$: routes = gestesBail(conseil);
	$: client = conseil ? accesDuConseil : accesDuBailleur;
	$: bailOuvert = ouvertOuSeul(groupe.baux, lotChoisi, (b, id) => b.id === id);
	$: if (!ouvert || bailATerminer?.id !== bailOuvert?.id) bailATerminer = null;

	//  Le bailleur ne lit que ses baux : son propre nom, sur chacun, ne lui apprendrait rien.
	$: precision = [
		conseil ? phraseBailleur(groupe.baux, $t) : '',
		groupe.baux.length > 1 ? $tn('{n} lot', '{n} lots', groupe.baux.length) : '',
	]
		.filter(Boolean)
		.join(SEPARATEUR.point);
	//  Un par lot seulement s'ils diffèrent : sinon le bandeau l'a déjà dit.
	$: bailleurParLot = conseil && bailleursDe(groupe.baux).length > 1;

	function plierSection() {
		const ouvre = !ouvert;
		surBascule();
		if (ouvre) enVueApresRendu(racine);
	}

	async function confirmerTerminer() {
		if (!bailATerminer) return;
		const cible = bailATerminer;
		await tenter(async () => {
			const updated = await routes.terminer(cible.id, {
				date_sortie_reelle: dateSortie || null,
			});
			baux = remplacerParId(baux, updated);
			bailATerminer = null;
			//  Une date à venir n'éteint rien aujourd'hui (#4132) : on ne dit pas « terminé ».
			toast(
				'success',
				bailEnCours(updated)
					? $t('Sortie enregistrée : accès gardés jusqu’au {date} inclus', {
							date: fmtDateShort(updated.date_sortie_reelle),
						})
					: $t('Bail terminé'),
			);
		});
	}

	/**  Le locataire reste (#4132) : rien n'avait bougé, le bail reprend tel quel. */
	const annulerSortie = (bail: Bail) =>
		tenter(async () => {
			baux = remplacerParId(baux, await routes.annulerSortie(bail.id));
		}, $t('Sortie annulée'));

	/**  Recoud la liste d'objets d'un bail après un geste de `InventaireBail` (#806). */
	function majObjets(bailId: number, objets: ObjetRemis[]) {
		baux = baux.map((b) => (b.id === bailId ? { ...b, objets } : b));
	}

	async function affecterAuto(bail: Bail) {
		try {
			const accesAll = await client.lire(bail.id);
			const vigikIds: number[] = [];
			const tcIds: number[] = [];
			for (const a of accesAll) {
				if (!a.eligible_transfert || a.chez_locataire || !a.recommande) continue;
				if (a.type === 'vigik') vigikIds.push(a.id);
				else tcIds.push(a.id);
			}
			if (vigikIds.length === 0 && tcIds.length === 0) {
				toast('info', $t('Aucun accès à affecter automatiquement'));
				return;
			}
			await client.remettre(bail.id, { vigik_ids: vigikIds, tc_ids: tcIds });
			const n = vigikIds.length + tcIds.length;
			toast(
				'success',
				$tn('{n} accès affecté automatiquement', '{n} accès affectés automatiquement', n),
			);
			const lecture = lireBaux();
			if (lecture) baux = await lecture;
		} catch (e) {
			toast('error', messageErreur(e, $t("Erreur lors de l'affectation automatique")));
		}
	}
</script>

<div class="carte-locataire cible-defilement" class:ouverte={ouvert} bind:this={racine}>
	<SectionRepliee
		enSerie
		garder
		titre={nomLocataire(groupe.bail, $t)}
		{precision}
		{ouvert}
		surBascule={plierSection}
	>
		<svelte:fragment slot="etat"><BadgeStatutBail statut={groupe.bail.statut} /></svelte:fragment>
		<div class="card">
			<EntetePersonneBail
				bail={groupe.bail}
				{ouvrirEditionLocataire}
				bienvenuePubliee={conseil ? () => (baux = accueillie(baux, groupe.cle)) : null}
			/>

			{#each groupe.baux as bail (bail.id)}
				<BlocBail
					{bail}
					lieu={lieux.get(bail.lot_id) ?? ''}
					precision={bailleurParLot ? phraseBailleur([bail], $t) : ''}
					avecStatut={groupe.baux.length > 1}
					modifiable={bail.statut !== 'termine'}
					ouvert={bailOuvert?.id === bail.id}
					surBascule={() => (lotChoisi = basculer(bailOuvert?.id ?? null, bail.id))}
					historique={routes.historique}
					commenter={routes.commenter}
					onObjets={(objets) => majObjets(bail.id, objets)}
				>
					{#snippet gestes()}
						{#if bail.statut !== 'termine'}
							<!--  Les badges se gèrent bail par bail, pour le bailleur comme pour le
							      conseil : le Vigik de l'appartement, la télécommande du parking
							      (#3934, #3974). -->
							<button class="btn btn-xs btn-outline" on:click={() => ouvrirAccesBail(bail)}>
								🔑 {$t('Accès')}
							</button>
							{#if peutConfier(bail, conseil)}
								<button
									class="btn btn-xs btn-outline"
									on:click={() => affecterAuto(bail)}
									title={$t('Affecter automatiquement les accès recommandés')}
								>
									🪄 {$t('Auto')}
								</button>
							{/if}
							{#if (bail.date_sortie_reelle ?? '') > jourIso()}
								<button class="btn btn-xs btn-outline" on:click={() => annulerSortie(bail)}>
									{$t('Annuler la sortie')}
								</button>
							{/if}
							<!--  Le MODE se lit sur le bouton qui l'a ouvert
							      (`aria-pressed`, `ux-patterns` §13 bis). -->
							<button
								class="btn btn-xs btn-danger"
								aria-pressed={bailATerminer?.id === bail.id}
								on:click={() => {
									bailATerminer = bailATerminer?.id === bail.id ? null : bail;
									dateSortie = '';
								}}
							>
								{bailATerminer?.id === bail.id ? $t('Annuler') : $t('Terminer')}
							</button>
						{/if}
						{#if conseil}
							<button class="btn btn-xs btn-danger" on:click={() => supprimer(bail)}>
								🗑️ {$t('Supprimer')}
							</button>
						{/if}
					{/snippet}

					<!--  Le geste s'ouvre DANS la carte du bail (#889) : il était en
					      fenêtre, pour UN champ de date sur un objet de liste. -->
					{#snippet enPlace()}
						{#if bailATerminer?.id === bail.id}
							<GesteEnPlace
								danger
								question={$t('Confirmer la fin du bail de {nom} ?')}
								gras={{ nom: nomLocataire(bail, $t) }}
								onAnnuler={() => (bailATerminer = null)}
								onValider={confirmerTerminer}
							>
								<label class="field champ-moyen">
									{$t('Date de sortie réelle')}
									<input type="date" bind:value={dateSortie} />
								</label>
								{#if dateSortie > jourIso()}
									<p class="text-muted-sm">
										{$t('Le locataire garde son lot et ses badges jusqu’au {date} inclus.', {
											date: fmtDateShort(dateSortie),
										})}
										{$t('S’il a un compte, il en est averti.')}
									</p>
								{/if}
							</GesteEnPlace>
						{/if}
					{/snippet}

					{#snippet details()}
						{#if bail.statut !== 'termine'}
							<BadgesDuBail
								{bail}
								acces={$badges.parBail?.get(bail.id) ?? null}
								echec={$badges.echec}
								{client}
								modifiable={peutConfier(bail, conseil)}
								onChange={() => badges.relire(client)}
							/>
						{/if}
					{/snippet}
				</BlocBail>
			{/each}
		</div>
	</SectionRepliee>
</div>

<style>
	/*  Ce qu'on a ouvert tient à SON bandeau, et se détache du locataire suivant. */
	.carte-locataire.ouverte {
		margin-bottom: 1.25rem;
	}
	.carte-locataire > :global(.sr-section > .sr-contenu) {
		margin-top: 0.35rem;
	}
	.carte-locataire .card {
		padding: 1.25rem;
	}
</style>
