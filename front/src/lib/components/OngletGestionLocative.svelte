<!--
  **L'onglet « Gestion locative »** de « Mes lots & accès » : les baux d'un
  bailleur, ses locataires, et ce qu'il leur a confié. En mode `conseil`, l'onglet
  « Baux » de l'Espace CS : tous les baux. Le mode est un paramètre, jamais le rôle
  de qui regarde (#3918) : le conseil qui loue son lot ne voit ici que ses baux.

  ## Pourquoi extrait (12/09/2026, #928)

  La page a reçu deux sous-onglets d'accès, et le plafond de modularité a refusé
  les quarante-trois lignes que cela lui ajoutait. C'est le refus attendu : #928
  l'avait annoncé avant d'écrire une ligne — *« il faut factoriser dans `mon-lot`
  d'abord »*.

  🔴 Trois migrations vers `tenter` n'ont pas suffi (neuf lignes), et c'est une
  information : ce fichier n'était pas long par duplication, il était long parce
  qu'il porte DEUX écrans — les lots et la gestion locative. La coupe suit donc
  cette frontière-là, celle que la barre d'onglets dessine déjà.

  ## Ses gestes vivent ici (01/10/2026, #779)

  Créer, terminer et supprimer un bail, recoudre son inventaire, affecter ses
  accès : ces gestes n'ont jamais servi qu'à cet onglet, et la page les tenait
  pour les lui redescendre en dix-sept props. La raison donnée — « les modales
  de confirmation vivent dans l'écran » — est tombée avec elles : terminer se
  confirme EN PLACE dans la carte (`GesteEnPlace`), et supprimer passe par
  `confirmerPuis(SUPPRESSION(…))`.

  ⚠️ Restent à l'écran hôte la liste des baux, l'ouverture de la création et la
  correction et les accès d'un bail (`GestesBail`), qu'ouvre aussi la vue bailleur.
-->
<script lang="ts">
	import { remplacerParId } from '#lib/utils.ts';
	import FormulaireBail from '#lib/components/FormulaireBail.svelte';
	import BadgesDuBail from '#lib/components/BadgesDuBail.svelte';
	import BauxSupprimes from '#lib/components/BauxSupprimes.svelte';
	import LotsRendus from '#lib/components/LotsRendus.svelte';
	import LocatairesSuccessifs from '#lib/components/LocatairesSuccessifs.svelte';
	import BlocBail from '#lib/components/BlocBail.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import Onglet from '#lib/components/Onglet.svelte';
	import { quandAuthResolue } from '#lib/stores/auth.ts';
	import { TITRE_ARCHIVES } from '#lib/archives.ts';
	import { accesDuBailleur, accesDuConseil, badgesDesBaux, peutConfier } from '#lib/acces-bail.ts';
	import { bailleur as bailApi, type Bail, type MonLot, type ObjetRemis } from '#lib/api/index.ts';
	import {
		accueillie,
		bailEnCours,
		champsLocataire,
		gestesBail,
		lotsACocher,
		lotsDuConseil,
		nomLocataire,
		parPersonne,
		refusBailNeuf,
		suiteDeLaSuppression,
		type ArrivantDeclare,
		type LotsDuConseil,
	} from '#lib/bail.ts';
	import { confirmerPuis, SUPPRESSION } from '#lib/confirmation.ts';
	import { messageErreur, relireApresEcriture, tenter } from '#lib/erreurs.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { fmtDateShort, jourIso } from '#lib/date.ts';

	//  Les routes viennent de la TABLE, jamais écrites ici (`lint:pages`).
	//  Les sous-onglets de l'écran qui l'accueille : l'Espace CS ou Mes lots.
	$: ROUTE_BAUX_ACTIFS = conseil
		? routeSousOnglet('espace-cs', 'baux', 'actif')
		: routeSousOnglet('mon-lot', 'location', 'actif');
	$: ROUTE_BAUX_ARCHIVES = conseil
		? routeSousOnglet('espace-cs', 'baux', 'archives')
		: routeSousOnglet('mon-lot', 'location', 'archives');
	import { routeSousOnglet } from '#lib/routes-onglets.ts';
	import EntetePersonneBail from '#lib/components/EntetePersonneBail.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { lotSitue } from '#lib/nom-lot.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	/**  Les baux — LIÉS : la vue bailleur de la page les lit aussi, et chaque
	 *   geste d'ici les met à jour. */
	export let baux: Bail[] = [];
	export let bauxActifs: Bail[] = [];
	export let bauxTermines: Bail[] = [];
	export let bauxLoading = false;
	/**  Non vide : les baux n'ont pas pu être lus — jamais « aucun bail » (#519). */
	export let bauxErreur = '';
	export let lots: MonLot[] = [];
	/**  L'Espace CS (tous les baux, routes du conseil) ou Mes lots (les siens). */
	export let conseil = false;
	//  Où le conseil enregistre un arrivant (#3778), et qui est lié à chacun (#3883).
	let duConseil: LotsDuConseil = { lots: [], nommes: [] };
	quandAuthResolue(async () => {
		if (conseil) duConseil = await lotsDuConseil($t);
	});

	/** Le sous-onglet courant — « actif » ou « archives ». */
	export let bailTab = 'actif';

	/** La boîte de création, ouverte depuis l'en-tête ou la vue bailleur. */
	export let showNewBail = false;
	export let newBailLotIds: Set<number> = new Set();

	/**  Les gestes qui s'ouvrent aussi depuis la vue bailleur : la page les tient. */
	export let ouvrirEditionLocataire: (bail: Bail) => void;
	export let ouvrirAccesBail: (bail: Bail) => void;
	/**  Relire les baux que ce compte gère — la règle vit dans la page, qui
	 *   les charge selon le rôle. */
	export let lireBaux: () => Promise<Bail[]> | null;

	/** Le locataire qui a déclaré son arrivée (#4130) : le nouveau bail s'ouvre avec lui. */
	export let declare: ArrivantDeclare | null = null;
	$: if (declare) ouvrirPour(declare);
	function ouvrirPour(d: ArrivantDeclare) {
		newBail = champsLocataire({ date_entree: d.dateEntree });
		newBailLotIds = new Set(d.lotId ? [d.lotId] : []);
		showNewBail = true;
	}

	let newBail = champsLocataire();
	let savingBail = false;
	let newBailLocataireId: number | null = null;
	let bailATerminer: Bail | null = null;
	let dateSortie = '';

	async function creerBail() {
		const refus = refusBailNeuf(conseil, newBailLotIds, newBail, newBailLocataireId, $t);
		if (refus) return toast('error', refus);
		savingBail = true;
		try {
			const nouvellesBaux = await routes.creer({
				lot_ids: [...newBailLotIds],
				...newBail,
				locataire_id: newBailLocataireId ?? null,
				date_entree: newBail.date_entree || null,
				date_sortie_prevue: newBail.date_sortie_prevue || null,
			});
			const relus = conseil ? lireBaux() : null; //  le remplacé est terminé
			baux = relus ? await relus : [...nouvellesBaux, ...baux];
			showNewBail = false;
			declare = null;
			newBailLotIds = new Set();
			newBail = champsLocataire();
			//  L'état de la RECHERCHE de locataire vit dans `FormulaireBail` : il
			//  n'a d'existence que pendant la saisie. Le formulaire est démonté par
			//  `showNewBail = false`, donc il repart vierge — rien à réinitialiser
			//  ici, et surtout rien à réinitialiser DEUX fois.
			newBailLocataireId = null;
			toast(
				'success',
				nouvellesBaux.length > 1
					? $t('{n} baux créés', { n: nouvellesBaux.length })
					: $t('Bail créé'),
			);
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			savingBail = false;
		}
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

	/**  Supprimer un bail (conseil syndical) — confirmé par `SUPPRESSION`, comme
	 *   toute suppression définitive (`lint:suppression-confirmee`). La modale
	 *   écrite ici à la main en était la dernière copie avec celle des comptes. */
	function supprimerBail(bail: Bail) {
		return confirmerPuis(
			SUPPRESSION(
				$t('Le bail de {nom} et tous ses objets associés.', { nom: nomLocataire(bail, $t) }),
			),
			$t('Bail supprimé'),
			async () => {
				await bailApi.supprimerBail(bail.id);
				const avant = baux;
				baux = avant.filter((b) => b.id !== bail.id);
				await relireApresEcriture(async () => {
					baux = (await lireBaux()) ?? baux;
					const suite = suiteDeLaSuppression(bail, avant, baux, $t);
					if (suite) toast('info', suite);
				});
			},
		);
	}

	//  `confirmerRetour` et `supprimerObjet` sont partis dans `InventaireBail`
	//  (#806) : quatre gestes sur une sous-entité entièrement contenue dans le
	//  bail. La page n'en apprend que le résultat, par `on:change`.
	/**  Recoud la liste d'objets d'un bail après un geste du composant. */
	function majObjets(bailId: number, objets: ObjetRemis[]) {
		baux = baux.map((b) => (b.id === bailId ? { ...b, objets } : b));
	}

	//  Les badges de chaque bail en cours, en UNE lecture, relus dès que la liste change (#3955).
	$: routes = gestesBail(conseil);
	$: client = conseil ? accesDuConseil : accesDuBailleur;
	const badges = badgesDesBaux();
	function relireBadges(..._quand: unknown[]) {
		if (bauxActifs.length) void badges.relire(client);
	}
	$: if (!bauxLoading) relireBadges(baux);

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

	//  🔴 `typeLabel`, `statutObjetBadge` et `statutObjetLabel` sont partis AVEC le
	//  balisage qui les emploie (`InventaireBail`, #806). Les laisser ici aurait
	//  produit un tableau nu chez le voisin — le défaut de `standards/02` §4 ter,
	//  celui qui ne casse rien et qui se voit en production.

	//  🔴 Libellé et teinte d'un état se déclarent ensemble, dans `#lib/bail`.

	//  Un bloc par PERSONNE, ses lots dedans (`parPersonne`, la clé servie).
	$: grouped = parPersonne(bailTab === 'actif' ? bauxActifs : bauxTermines);

	//  Ceux du bailleur, ou TOUS ceux de la résidence pour le conseil (#3778).
	$: lotsCoches = conseil
		? lotsACocher(duConseil.lots, bauxActifs, true, $t, duConseil.nommes)
		: lotsACocher(lots, bauxActifs, false, $t);
</script>

<div class="colonne">
	<!--  🔴 LA BOÎTE DANS LA PAGE, et non une modale (#367 / #672).

	      « Nouveau bail » était la dernière modale de création du site. Elle y
	      avait échappé parce que `lint:formulaires` ne cherchait qu'un `<form>`,
	      et ce formulaire n'en porte aucun — seulement des `.field`.

	      ⚠️ Le corps vit dans `FormulaireBail.svelte` : cette page pesait 2 229
	      lignes, et le contrôle de modularité refusait d'y ajouter la moindre
	      ligne. Comme les huit refus précédents, il désignait un PLACEMENT — la
	      saisie d'un bail n'a rien à faire dans l'écran qui liste les lots, les
	      baux, les accès et les diagnostics. -->
	{#if showNewBail}
		<FormulaireBail
			lots={lotsCoches}
			intitule={conseil ? $t('Nouveau locataire') : null}
			bind:lotIds={newBailLotIds}
			bind:bail={newBail}
			bind:locataireId={newBailLocataireId}
			enregistrement={savingBail}
			compteDeclare={declare?.compte ?? null}
			on:annuler={() => {
				showNewBail = false;
				declare = null;
			}}
			on:enregistrer={creerBail}
		/>
	{/if}

	<!--  Deux LIENS, pas deux boutons : le sous-onglet a une adresse, donc il
	      s'envoie, le bouton Précédent le retrouve et le clic milieu l'ouvre à
	      côté. Et c'est `Onglet` qui les rend : `.bail-tabs` était une rangée
	      d'onglets de plus, avec ses 25 lignes de style et sans les trois marques
	      de l'onglet actif (`ux-patterns` §4 bis). -->
	<nav class="tabs sous-onglets" aria-label={$t('Baux')}>
		<Onglet href={ROUTE_BAUX_ACTIFS} actif={bailTab === 'actif'}>
			{$t('Baux actifs ({n})', { n: bauxActifs.length })}
		</Onglet>
		<Onglet href={ROUTE_BAUX_ARCHIVES} actif={bailTab === 'archives'}>
			{$t(TITRE_ARCHIVES)} ({bauxTermines.length})
		</Onglet>
	</nav>

	<EtatListe
		chargement={bauxLoading}
		erreur={bauxErreur}
		vide={grouped.length === 0}
		titreVide={bailTab === 'actif' ? $t('Aucun bail actif.') : $t('Aucun bail terminé.')}
	>
		{#each grouped as group (group.cle)}
			{@const premierBail = group.bail}
			<div class="card carte-locataire">
				<EntetePersonneBail
					bail={premierBail}
					{ouvrirEditionLocataire}
					bienvenuePubliee={conseil ? () => (baux = accueillie(baux, group.cle)) : null}
				/>

				<!-- Détails par bail (lot) -->
				{#each group.baux as bail (bail.id)}
					{@const lot = [...lots, ...duConseil.lots].find((l) => l.id === bail.lot_id)}
					<BlocBail
						{bail}
						lieu={lot ? lotSitue(lot.batiment_situation, lot.nom_du_lot) : ''}
						avecStatut={group.baux.length > 1}
						modifiable={bail.statut !== 'termine'}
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
								<button
									class="btn btn-xs btn-danger"
									on:click={() => {
										void supprimerBail(bail);
									}}
								>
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
		{/each}
	</EtatListe>

	{#if bailTab === 'archives'}
		<BauxSupprimes charger={routes.supprimes} />
		<LotsRendus charger={routes.rendus} />
		{#if conseil}<LocatairesSuccessifs />{/if}
	{/if}
</div>

<style>
	/*  Le style suit le BALISAGE : ces règles étaient restées dans l'écran quand
	    l'onglet est parti ici (12/09/2026, #928). */
	.sous-onglets {
		margin-bottom: 1.5rem;
	}
	/*  `.lbc-lot-badge` est dans la charte depuis le 30/09/2026 (#779). */
	.colonne {
		max-width: 900px;
	}
	.carte-locataire {
		margin-bottom: 1.5rem;
		padding: 1.25rem;
	}
</style>
