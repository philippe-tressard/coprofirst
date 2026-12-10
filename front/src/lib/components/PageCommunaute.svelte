<!--
  PageCommunaute.svelte — l'écran **Communauté** : sondages, boîte à idées et
  petites annonces.

  ## Pourquoi ce n'est plus une route (05/09/2026)

  Les trois rubriques ont désormais chacune leur adresse — `/sondages`, `/idees`,
  `/annonces` — parce qu'un onglet qui n'a pas d'URL ne peut pas s'envoyer. Trois
  routes, un seul écran : le contenu vit donc ici, et les trois `+page.svelte` ne
  font que le monter avec l'onglet que leur `load` a résolu.

  ⚠️ L'onglet est une PROPRIÉTÉ, jamais un état local : c'est le chemin qui décide.
  Le basculement d'onglet est une navigation (`<a href>` dans `BarreOnglets`), pas
  une affectation — sans quoi la barre d'adresse mentirait sur ce qu'on regarde,
  ce qui était exactement le défaut d'origine.
-->
<script lang="ts">
	import ChargementDiffere from '#lib/components/ChargementDiffere.svelte';
	import EntetePage from '#lib/components/EntetePage.svelte';
	import { IDEE_BADGE } from '#lib/idees.ts';
	import OngletAnnonces from '#lib/components/OngletAnnonces.svelte';
	import { goto } from '$app/navigation';
	import {
		sondages as sondagesApi,
		idees as ideesApi,
		annonces as annoncesApi,
		signalements as signalementsApi,
		type CibleSignalement,
		type Idee,
		type PetiteAnnonce,
		type Signalement,
		type Sondage,
		type SondageDetail,
	} from '#lib/api/index.ts';
	import { currentUser, estModerateur, isGestionnaire } from '#lib/stores/auth.ts';
	import { quandAuthResolue } from '#lib/stores/auth.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import {
		getPageConfig,
		configStore,
		siteNomStore,
		defautsDePage,
	} from '#lib/stores/pageConfig.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { confirmerPuis, SUPPRESSION } from '#lib/confirmation.ts';
	import { signaler as signalerContenu } from '#lib/signalements.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { essayer } from '#lib/chargement.ts';
	import ListeSondages from '#lib/components/ListeSondages.svelte';
	import ListeEtArchives from '#lib/components/ListeEtArchives.svelte';
	import OngletIdees from '#lib/components/OngletIdees.svelte';
	import OngletAvis from '#lib/components/OngletAvis.svelte';
	import { AVIS } from '#lib/entites/avis.ts';
	import { marquerDonneesAffichees, trackTabView } from '#lib/telemetry.ts';
	import { cibleDuHash, revelerCible } from '#lib/deepLink.ts';
	import BarreOnglets from '#lib/components/BarreOnglets.svelte';
	import PanneauModeration from '#lib/components/PanneauModeration.svelte';
	import { routeOnglet } from '#lib/routes-onglets.ts';
	import { t } from '#lib/i18n/index.ts';

	$: _pc = getPageConfig($configStore, 'communaute', defautsDePage('communaute'), $t);
	$: _siteNom = $siteNomStore;

	/**  L'onglet à rendre, résolu par le `load` de la route depuis le chemin. Il
	 *   n'est pas modifiable ici : on change d'onglet en NAVIGUANT. */
	export let onglet: string;
	$: trackTabView(onglet);

	// Ban communauté
	let banMessage = '';
	//  Vide = chargé sans encombre. Non vide = on n'a PAS pu regarder, et l'écran
	//  doit le dire au lieu d'annoncer « aucun » (#519).
	let erreurSondages = '';
	let erreurIdees = '';
	let erreurAnnonces = '';

	// Sondages — l'état de SAISIE vit dans `FormulaireSondage.svelte` : le ciblage
	// (périmètre, destinataires), les options et les canaux y sont désormais, avec
	// le reste des formulaires du site. Ne restent ici que la LISTE et ses actions.
	let sondages: Sondage[] = [];

	//  🔴 La partition courants / Archives est portée par `ListeEtArchives`, sur
	//  le `s.archivee` que le SERVEUR calcule (`app/utils/archivage.py`, #515) :
	//  la recalculer ici en ferait une seconde règle (délai réglable en admin).
	let sondagesLoading = true;
	let showFormSondage = false;
	//  Le droit de créer un sondage est SERVI (`GET /sondages/gestes`, #2654) — le
	//  site et l'app iOS lisent le même champ. Fermé tant qu'il n'est pas lu.
	let peutCreerSondage = false;

	//  « Clos ? » se lit dans `s.cloture`, que le SERVEUR calcule (#468) : comparer
	//  `cloture_le` à l'heure du navigateur le rendait fonction du fuseau (§16).

	//  La correction d'un sondage (#783). L'état vit ICI, pas dans
	//  `ListeSondages` : celui-ci est rendu DEUX fois (courants et Archives), et
	//  l'y mettre en aurait monté deux exemplaires sur le même sondage.
	//
	//  🔴 Une FICHE (`SondageDetail`), jamais la ligne de la liste (#1661) : la liste
	//  (`GET /sondages`) ne porte pas les options, et le formulaire les corrige par
	//  leur `id`. Ouvert avec la ligne de la liste, il montrait deux champs vides, et
	//  ce qu'on y tapait était ignoré — l'enregistrement ne renvoie que les options
	//  qui ont un `id`.
	let editSondage: SondageDetail | null = null;

	async function modifierSondage(s: Sondage, e: Event) {
		//  Le `preventDefault` date du temps où la carte ÉTAIT un lien : il ne sert
		//  plus (#1329, lien étiré sous des boutons qui ne sont plus dedans), et il
		//  est sans effet sur un bouton.
		e.preventDefault();
		if (editSondage?.id === s.id) {
			editSondage = null;
			return;
		}
		try {
			editSondage = await sondagesApi.get(s.id);
		} catch (err) {
			toast('error', messageErreur(err, $t('Impossible de charger le sondage')));
		}
	}

	async function arreterSondage(s: Sondage, e: Event) {
		e.preventDefault();
		await confirmerPuis(
			$t('Stopper le sondage « {question} » maintenant ?', { question: s.question }),
			$t('Sondage stoppé'),
			async () => {
				await sondagesApi.cloturer(s.id);
				//  `cloture` AUSSI : c'est lui que l'affichage lit désormais. Ne poser que
				//  `cloture_forcee` laisserait la carte inchangée jusqu'au rechargement.
				sondages = sondages.map((x) =>
					x.id === s.id ? { ...x, cloture_forcee: true, cloture: true } : x,
				);
			},
		);
	}

	async function supprimerSondage(s: Sondage, e: Event) {
		e.preventDefault();
		await confirmerPuis(
			SUPPRESSION($t('Le sondage « {question} »', { question: s.question })),
			$t('Sondage supprimé'),
			async () => {
				await sondagesApi.supprimer(s.id);
				sondages = sondages.filter((x) => x.id !== s.id);
			},
		);
	}

	// Idées
	let idees: Idee[] = [];
	let ideesLoading = true;
	let showFormIdee = false;
	let filtreStatut = '';

	//  Les annonces : la page les CHARGE (un seul `Promise.all` pour les trois
	//  rubriques) et les lie à `OngletAnnonces`, qui porte tout le reste — filtres,
	//  formulaires, gestes. `expandedAnnonce` reste ici parce qu'un lien profond
	//  (`#annonce-12`) la désigne avant que l'onglet ne soit monté.
	let annonces: PetiteAnnonce[] = [];
	let annoncesLoading = true;
	let showFormAnnonce = false;
	let showFormAvis = false;
	let peutDeposerAvis = false;
	let expandedAnnonce: number | null = null;

	const statutClass = (s: string) => IDEE_BADGE[s] ?? 'badge-gray';

	$: filteredIdees = filtreStatut ? idees.filter((i) => i.statut === filtreStatut) : idees;
	$: sortedIdees = [...filteredIdees].sort((a, b) => b.nb_votes - a.nb_votes);

	function ideeCreee() {
		//  La liste est rechargée plutôt que complétée localement : le compteur de
		//  votes et le statut sont calculés par le serveur.
		ideesApi.list().then((l) => (idees = l));
		showFormIdee = false;
	}

	async function voter(id: number) {
		//  ⚠️ Le message de succès vient du SERVEUR (« vote retiré », « vote
		//  enregistré ») : il n'est connu qu'après l'appel, d'où le `toast` à
		//  l'intérieur plutôt qu'en second argument de `tenter`.
		await tenter(async () => {
			const res = await ideesApi.voter(id);
			idees = await ideesApi.list();
			toast('success', res.message ?? $t('Vote enregistré'));
		});
	}

	async function changeStatut(id: number, statut: string) {
		await tenter(async () => {
			await ideesApi.updateStatut(id, statut);
			idees = idees.map((i) => (i.id === id ? { ...i, statut } : i));
		}, $t('Statut mis à jour'));
	}

	async function deleteIdee(id: number) {
		await confirmerPuis(SUPPRESSION($t('Cette idée')), $t('Idée supprimée'), async () => {
			await ideesApi.delete(id);
			idees = idees.filter((i) => i.id !== id);
		});
	}

	// ── Réponses (idées + annonces) — composant partagé Reponses.svelte ──────────
	async function repondreIdee(id: number, contenu: string) {
		const publiee = await tenter(async () => {
			await ideesApi.repondre(id, contenu);
			idees = await ideesApi.list();
		}, $t('Réponse publiée'));
		//  🔴 L'échec doit REMONTER : `Reponses` ne vide son champ que si la
		//  promesse aboutit. L'avaler effacerait une réponse non publiée.
		if (!publiee) throw new Error('Réponse non publiée');
	}

	async function supprimerReponseIdee(ideeId: number, repId: number) {
		//  ⚠️ La confirmation est demandée par `Reponses`, qui porte le bouton.
		await tenter(async () => {
			await ideesApi.supprimerReponse(ideeId, repId);
			idees = await ideesApi.list();
		}, $t('Réponse supprimée'));
	}

	// ── Signalements / modération ────────────────────────────────────────────────
	//  Le dépliement du panneau est parti avec lui (`PanneauModeration`) : c'est son
	//  affaire, pas celle de l'écran.
	let signalements: Signalement[] = [];

	//  🔴 Un échec se dit au modérateur : taire la file lui fait croire qu'elle
	//  est vide (#1459).
	let erreurSignalements = '';
	//  🔴 Pas depuis `onMount` : il précède celui du layout, qui charge
	//  l'utilisateur. Sur un chargement direct, `$estModerateur` y était encore faux, et la
	//  file n'était JAMAIS demandée — le CS ne la voyait qu'après une navigation.
	quandAuthResolue(chargerSignalements);
	async function chargerSignalements() {
		if (!$estModerateur) return;
		[signalements, erreurSignalements] = await essayer(signalementsApi.liste('en_attente'), []);
	}

	//  Le geste lui-même vit dans `#lib/signalements` : il était écrit à
	//  l'identique ici et dans `sondages/[id]`. Ne reste que ce qui est PROPRE à
	//  cet écran — recharger la liste de modération quand on est au CS.
	const signaler = (cibleType: CibleSignalement, cibleId: number) =>
		signalerContenu(cibleType, cibleId, () => {
			if ($estModerateur) chargerSignalements();
		});

	async function resoudreSignalement(id: number, statut: 'traite' | 'rejete') {
		await tenter(
			async () => {
				await signalementsApi.resoudre(id, statut);
				signalements = signalements.filter((s) => s.id !== id);
			},
			statut === 'traite' ? $t('Signalement traité') : $t('Signalement ignoré'),
		);
	}

	//  🔴 Le MOTIF vient de l'API (`communaute_motif_refus`), il ne se recalcule
	//  pas ici. Cet écran portait sa propre copie de la règle — statut, ban
	//  définitif, ban probatoire — avec un troisième libellé, différent de celui
	//  que l'API renvoie dans sa 403 et de celui que l'administration notifie
	//  (29/08/2026). L'API décide et FORMULE ; l'écran choisit le GESTE.

	//  Le syndic et le mandataire n'ont que l'onglet Avis (#2075) : les trois
	//  autres portent `reserve: 'nonGestionnaire'`, et `BarreOnglets` les y mène.

	//  Pas `onMount` : il précède le layout qui charge l'utilisateur (#1486).
	quandAuthResolue(async () => {
		//  Un profil inadapté est déjà redirigé ci-dessus : ce qui reste ici est une
		//  suspension, qui s'affiche en bandeau plutôt qu'en redirection.
		if ($isGestionnaire) return; // l'onglet Avis charge ses avis lui-même
		if ($currentUser?.communaute_motif_refus) {
			banMessage = $currentUser.communaute_motif_refus;
			sondagesLoading = false;
			ideesLoading = false;
			annoncesLoading = false;
			return;
		}

		//  La liste des bâtiments n'est plus chargée ici : le sélecteur de périmètre
		//  lit l'arbre complet depuis son store, comme sur tous les autres écrans — un
		//  bâtiment n'est qu'un nœud parmi le parking, l'AFUL et les espaces.
		//  🔴 Un échec de chargement N'EST PAS une liste vide (19/08/2026).
		//
		//  Ces trois appels portaient `.catch(() => [])` : toute erreur — session
		//  expirée, 500, réseau — devenait un tableau vide, et l'écran affichait
		//  « Aucun sondage » / « Aucune annonce », c'est-à-dire EXACTEMENT le même
		//  rendu que s'il n'y avait rien. L'utilisateur a cru ses données perdues :
		//  deux sondages et trois annonces en cours dormaient en base pendant que
		//  l'écran affirmait le contraire.
		//
		//  C'est la règle 1 du projet, côté écran : une sortie vide n'est pas un
		//  constat (`standards/04`). On distingue donc les deux, et on le DIT.
		const [rS, rI, rA, rG] = await Promise.allSettled([
			sondagesApi.list(),
			ideesApi.list(),
			annoncesApi.list(),
			sondagesApi.gestes(),
		]);
		if (rG.status === 'fulfilled') peutCreerSondage = rG.value.peut_creer;
		if (rS.status === 'fulfilled') sondages = rS.value;
		else erreurSondages = messageErreur(rS.reason);
		if (rI.status === 'fulfilled') idees = rI.value;
		else erreurIdees = messageErreur(rI.reason);
		if (rA.status === 'fulfilled') annonces = rA.value;
		else erreurAnnonces = messageErreur(rA.reason);
		sondagesLoading = false;
		ideesLoading = false;
		annoncesLoading = false;
		marquerDonneesAffichees();

		// ── Lien profond ────────────────────────────────────────────────────────────
		//  L'ancre désigne un élément qui vit dans UNE rubrique précise. Sur la bonne
		//  route, on le révèle ; sur une autre, on navigue — sans cela « Voir
		//  l'annonce → » déposait le lecteur sur les sondages, où l'annonce n'est
		//  évidemment pas (bug signalé le 26/07/2026, et c'est le même défaut que
		//  l'onglet sans adresse : le lien connaissait la cible, pas l'écran).
		const idAnnonce = cibleDuHash('annonce');
		if (idAnnonce !== null) {
			expandedAnnonce = idAnnonce; // détails dépliés, comme après un dépôt
			if (onglet !== 'annonces') {
				goto(`${routeOnglet('communaute', 'annonces')}#annonce-${idAnnonce}`);
				return;
			}
			revelerCible(`annonce-${idAnnonce}`);
		}

		const idIdee = cibleDuHash('idee');
		if (idIdee !== null) {
			if (onglet !== 'idees') {
				goto(`${routeOnglet('communaute', 'idees')}#idee-${idIdee}`);
				return;
			}
			revelerCible(`idee-${idIdee}`);
		}
	});
</script>

<svelte:head><title>{_pc.titre} — {_siteNom}</title></svelte:head>

<!--  L'en-tête n'OUVRE plus : l'annulation vit à côté d'« Enregistrer » (norme du
      18/08/2026). Deux commandes pour un formulaire, c'est #367. -->
<EntetePage titre={_pc.titre} descriptif={_pc.descriptif} icone={_pc.icone || 'users-round'}>
	{#if onglet === 'sondages' && peutCreerSondage && !showFormSondage}
		<button class="btn btn-primary page-header-btn" on:click={() => (showFormSondage = true)}>
			{$t('+ Nouveau sondage')}
		</button>
	{:else if onglet === 'idees' && !showFormIdee}
		<button class="btn btn-primary page-header-btn" on:click={() => (showFormIdee = true)}>
			{$t('+ Nouvelle idée')}
		</button>
	{:else if onglet === 'annonces' && !showFormAnnonce}
		<button class="btn btn-primary page-header-btn" on:click={() => (showFormAnnonce = true)}>
			{$t('+ Déposer une annonce')}
		</button>
	{:else if onglet === 'avis' && peutDeposerAvis && !showFormAvis}
		<button class="btn btn-primary page-header-btn" on:click={() => (showFormAvis = true)}>
			+ {$t(AVIS.libelleNouveau)}
		</button>
	{/if}
</EntetePage>

{#if banMessage}
	<div class="alert bannissement">
		⛔ {banMessage}
	</div>
{:else}
	<BarreOnglets pageId="communaute" actif={onglet} />

	{#if $estModerateur && erreurSignalements}
		<EtatListe compact erreur={erreurSignalements} />
	{:else if $estModerateur && signalements.length > 0}
		<PanneauModeration
			{signalements}
			on:resoudre={(e) => resoudreSignalement(e.detail.id, e.detail.decision)}
		/>
	{/if}

	{#if onglet === 'sondages'}
		{#if showFormSondage && peutCreerSondage}
			<ChargementDiffere charger={() => import('#lib/components/FormulaireSondage.svelte')}>
				{#snippet contenu(FormulaireSondage)}
					<FormulaireSondage
						on:cree={async () => {
							sondages = await sondagesApi.list();
							showFormSondage = false;
						}}
						on:annule={() => (showFormSondage = false)}
					/>
				{/snippet}
			</ChargementDiffere>
		{/if}

		<!--  🔴 LA CORRECTION S'OUVRE DANS LA CARTE (10/10/2026), comme celle d'une
		      annonce ou d'une idée depuis #787 (« c'est tout en bas, et on ne voit
		      pas »). Elle était montée AU-DESSUS de la liste parce que la carte
		      était un `<a>` : un formulaire dans un lien n'est rendu correctement
		      par aucun navigateur. Ce n'est plus vrai depuis #1329 — la carte est
		      un bloc, et son lien étiré se retire pendant la correction.

		      L'état reste ICI, une seule fois : `ListeSondages` est rendu deux fois
		      (courants et Archives), et n'en reçoit que l'identifiant. `{#key}`
		      remonte le composant d'un sondage à l'autre : ses champs sont
		      initialisés une seule fois, à la construction. -->
		<EtatListe
			chargement={sondagesLoading}
			erreur={erreurSondages}
			vide={sondages.length === 0}
			titreErreur={$t("Impossible d'afficher les sondages")}
			titreVide={$t('Aucun sondage')}
			messageVide={$t('Les sondages du conseil syndical apparaîtront ici.')}
		>
			<ListeEtArchives
				liste={sondages}
				titreVideCourant={$t('Aucun sondage en cours')}
				messageVideCourant={$t('Les sondages clos sont rangés dans les Archives, ci-dessous.')}
			>
				<svelte:fragment let:items>
					<ListeSondages
						sondages={items}
						{arreterSondage}
						{supprimerSondage}
						{modifierSondage}
						editId={editSondage?.id ?? null}
					>
						<svelte:fragment slot="formulaire">
							{#if editSondage}
								{#key editSondage.id}
									<ChargementDiffere
										charger={() => import('#lib/components/FormulaireSondage.svelte')}
									>
										{#snippet contenu(FormulaireSondage)}
											<FormulaireSondage
												sondage={editSondage}
												on:modifie={async () => {
													sondages = await sondagesApi.list();
													editSondage = null;
												}}
												on:annule={() => (editSondage = null)}
											/>
										{/snippet}
									</ChargementDiffere>
								{/key}
							{/if}
						</svelte:fragment>
					</ListeSondages>
				</svelte:fragment>
			</ListeEtArchives>
		</EtatListe>
	{/if}

	{#if onglet === 'idees'}
		<OngletIdees
			idees={sortedIdees}
			chargement={ideesLoading}
			erreur={erreurIdees}
			bind:filtreStatut
			showForm={showFormIdee}
			currentUserId={$currentUser?.id}
			estCS={$estModerateur}
			{statutClass}
			onVoter={voter}
			onChangerStatut={changeStatut}
			onSupprimer={deleteIdee}
			onSignaler={signaler}
			onRepondre={repondreIdee}
			onSupprimerReponse={supprimerReponseIdee}
			on:cree={ideeCreee}
			on:annule={() => (showFormIdee = false)}
		/>
	{/if}

	{#if onglet === 'annonces'}
		<OngletAnnonces
			bind:annonces
			chargement={annoncesLoading}
			erreur={erreurAnnonces}
			bind:showForm={showFormAnnonce}
			bind:expandedAnnonce
			currentUserId={$currentUser?.id}
			onSignaler={signaler}
		/>
	{/if}

	{#if onglet === 'avis'}
		<OngletAvis bind:showForm={showFormAvis} bind:peutDeposer={peutDeposerAvis} />
	{/if}
{/if}

<!-- /banMessage else -->

<style>
	.bannissement {
		margin: 2rem 0;
		padding: 1.5rem;
		border-radius: 10px;
		text-align: center;
		font-size: var(--fs-2xl);
	}
</style>
