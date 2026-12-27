<script lang="ts">
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import Badge from '#lib/components/Badge.svelte';
	import EntetePage from '#lib/components/EntetePage.svelte';
	import ChangementMotDePasse from '#lib/components/ChangementMotDePasse.svelte';
	import { clesHeritees, DEFAUTS_NOTIFS } from '#lib/preferences.ts';
	import { LIBELLES_STATUT, STATUTS_DEMANDABLES } from '#lib/roles.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import ChoixTheme from '#lib/components/ChoixTheme.svelte';
	import ChoixLangue from '#lib/components/ChoixLangue.svelte';
	import ChoixSaisieAffaire from '#lib/components/ChoixSaisieAffaire.svelte';
	import PreferencesAffichageNotifs from '#lib/components/PreferencesAffichageNotifs.svelte';
	import { onMount } from 'svelte';
	import { currentUser, setUser } from '#lib/stores/auth.ts';
	import {
		arrivees,
		auth as authApi,
		lots as lotsApi,
		type ArriveeDeclaree,
		type MaDemandeProfil,
		type MonLot,
		type User,
	} from '#lib/api/index.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import {
		getPageConfig,
		configStore,
		modeDemoStore,
		siteNomStore,
		defautsDePage,
	} from '#lib/stores/pageConfig.ts';
	import ChargementPartiel from '#lib/components/ChargementPartiel.svelte';
	import HistoriqueDemandes from '#lib/components/HistoriqueDemandes.svelte';
	import { STATUT_DEMANDE_BADGE, STATUT_DEMANDE_LABEL } from '#lib/demandes.ts';
	import { essayer, messagePartiel } from '#lib/chargement.ts';
	import DroitsRgpd from '#lib/components/DroitsRgpd.svelte';
	import PersonnesMasquees from '#lib/components/PersonnesMasquees.svelte';
	import MesTelevisions from '#lib/components/MesTelevisions.svelte';
	import MesIdentites from '#lib/components/MesIdentites.svelte';
	import MesPasskeys from '#lib/components/MesPasskeys.svelte';
	import InformationsCompte from '#lib/components/InformationsCompte.svelte';
	import InformationsPersonnelles from '#lib/components/InformationsPersonnelles.svelte';
	import MonArrivee from '#lib/components/arrivee/MonArrivee.svelte';
	import DemarcheArrivant from '#lib/components/DemarcheArrivant.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import { t } from '#lib/i18n/index.ts';

	$: _pc = getPageConfig($configStore, 'profil', defautsDePage('profil'), $t);
	$: _siteNom = $siteNomStore;

	// ── Notifications ─────────────────────────────────────────────────────────
	let valeursNotifs: Record<string, boolean> = { ...DEFAUTS_NOTIFS };
	//  Les clés jamais réglées : l'écran dit alors « hérité », plutôt que de laisser
	//  croire à un choix que personne n'a fait (#1147).
	let heritees: Set<string> = new Set(Object.keys(DEFAUTS_NOTIFS));
	let restreindreAMesBatiments = false;

	// ── Lots ──────────────────────────────────────────────────────────────────
	let mesLots: MonLot[] = [];
	/** Ce que j'ai dit de mon arrivée (#4130) — `null` : pas encore lu, ou illisible. */
	let arrivee: ArriveeDeclaree | null = null;

	// ── Demandes de modif profil ───────────────────────────────────────────────
	let demandes: MaDemandeProfil[] = [];
	let demandesLoading = true;
	/** Non vide = une des trois listes du profil n'a pas pu être chargée. */
	let erreurChargement = '';
	let showDemandeForm = false;
	let batiments: { id: number; numero: string }[] = [];
	let demandeStatut = '';
	let demandeBatimentId: number | null = null;
	let demandeMotif = '';
	let savingDemande = false;

	$: demandePending = demandes.find((d) => d.statut_demande === 'en_attente') ?? null;

	// ── Labels ─────────────────────────────────────────────────────────────────

	//  🔴 Libellés dans `#lib/roles` (#801) — voir l'en-tête de ce module : la
	//  table était écrite six fois, et celle-ci écrivait « Copropriétaire
	//  Résident » là où le tableau de bord écrivait « Copropriétaire résident ».

	//  ⚠️ Le vocabulaire d'une demande vit dans `#lib/demandes` : cette page ET
	//  `HistoriqueDemandes` le lisent. Je l'avais d'abord emporté avec la table
	//  extraite — la page s'en sert aussi, quarante lignes plus haut.

	// ── Init ──────────────────────────────────────────────────────────────────
	//  L'initialisation suit le STORE, pas le montage — la raison est écrite dans
	//  `InformationsPersonnelles`, qui en fait autant pour l'identité et le contact.
	let champsInitialises = false;
	$: if ($currentUser && !champsInitialises) {
		champsInitialises = true;
		initialiserDepuis($currentUser);
	}

	function initialiserDepuis(u: User) {
		//  La démarche « Nouvel arrivant » s'initialise dans `DemarcheArrivant`.

		//  Préférences d'e-mail. L'ancien format (huit clés `*_app` / `*_mail`) est
		//  converti par la migration 0145 ; le repli sur les défauts couvre les
		//  comptes qu'elle n'aurait pas atteints — un compte créé entre le
		//  déploiement de l'API et celui du front, par exemple.
		heritees = clesHeritees(u.preferences_notifications);
		try {
			const lues = JSON.parse(u.preferences_notifications || '{}');
			for (const cle of Object.keys(DEFAUTS_NOTIFS)) {
				valeursNotifs[cle] = typeof lues?.[cle] === 'boolean' ? lues[cle] : DEFAUTS_NOTIFS[cle];
			}
		} catch {
			valeursNotifs = { ...DEFAUTS_NOTIFS };
		}
		valeursNotifs = valeursNotifs; // Svelte 4 : réassigner pour propager
		restreindreAMesBatiments = u.restreindre_a_mes_batiments ?? false;
	}

	onMount(async () => {
		//  🔴 Aucune de ces trois listes n'a d'état « vide » à l'écran : elles se
		//  rendent `{#if …length > 0}`. Un échec ne produisait donc RIEN — ni
		//  liste, ni message —, et la ligne « Lot(s) » disparaissait comme si le
		//  compte n'en avait aucun (#522). D'où le bandeau plutôt qu'un état de
		//  liste : il n'y a pas de vide à distinguer, il y a un silence à rompre.
		const [[lots, eLots], [bats, eBats], [dite, eDite]] = await Promise.all([
			essayer<MonLot[]>(lotsApi.mesList(), []),
			essayer<{ id: number; numero: string }[]>(authApi.batiments(), []),
			essayer<ArriveeDeclaree | null>(arrivees.laMienne(), null),
		]);
		arrivee = dite;
		mesLots = lots;
		batiments = bats;

		const [dem, eDem] = await essayer<MaDemandeProfil[]>(authApi.mesDemandes(), []);
		demandes = dem;
		demandesLoading = false;
		erreurChargement = messagePartiel(eLots, eBats, eDite, eDem);
	});

	// ── Actions ───────────────────────────────────────────────────────────────
	async function saveNotifs(valeurs: Record<string, boolean>, restreindre: boolean) {
		const prefs = JSON.stringify(valeurs);
		await tenter(
			async () => {
				const updated = await authApi.updateMe({
					preferences_notifications: prefs,
					restreindre_a_mes_batiments: restreindre,
				});
				setUser(updated);
				valeursNotifs = valeurs;
				//  Enregistrer, c'est choisir : plus rien n'est hérité après ce geste,
				//  même si la valeur n'a pas bougé. Le laisser afficher « hérité »
				//  après un enregistrement redirait le contraire de ce qui vient
				//  d'être fait.
				heritees = new Set();
				restreindreAMesBatiments = restreindre;
			},
			$t('Préférences enregistrées'),
			$t("Erreur lors de l'enregistrement"),
		);
	}

	async function soumettreDemandeModif() {
		if (!demandeStatut && !demandeBatimentId) {
			toast('error', $t("Sélectionnez au moins un changement (profil d'utilisateur ou bâtiment)"));
			return;
		}
		savingDemande = true;
		await tenter(async () => {
			const d = await authApi.demanderModification({
				statut_souhaite: demandeStatut || null,
				batiment_id_souhaite: demandeBatimentId || null,
				motif: demandeMotif || null,
			});
			demandes = [d, ...demandes];
			showDemandeForm = false;
			demandeStatut = '';
			demandeBatimentId = null;
			demandeMotif = '';
		}, $t('Demande envoyée au conseil syndical'));
		savingDemande = false;
	}
</script>

<svelte:head><title>{_pc.titre} — {_siteNom}</title></svelte:head>

<EntetePage titre={_pc.titre} descriptif={_pc.descriptif} icone={_pc.icone || 'user'} />

<ChargementPartiel
	erreur={erreurChargement}
	consequence={$t(
		"Vos lots, la liste des bâtiments, vos réponses sur votre arrivée et l'historique de vos demandes peuvent être absents de cet écran.",
	)}
/>

<div class="largeur-saisie">
	<!-- ── Avatar + Infos personnelles ──────────────────────────────────────── -->
	<section class="card carte-profil">
		<InformationsPersonnelles bind:lots={mesLots} />
	</section>

	<!-- ── Informations résidence ────────────────────────────────────────────── -->
	<section class="card carte-profil">
		<h2 class="section-title">{$t('Résidence & statut')}</h2>

		<InformationsCompte lots={mesLots} />

		<!-- Demande de modification -->
		{#if demandePending}
			<div class="bloc-demande">
				<EncartAvertissement>
					<PhraseBalisee phrase={$t('{titre} :')} gras={{ titre: $t('Demande en attente') }} />
					{#if demandePending.statut_souhaite}
						{$t('changement de type vers « {type} »', {
							type: $t(
								LIBELLES_STATUT[demandePending.statut_souhaite] ?? demandePending.statut_souhaite,
							),
						})}
					{/if}
					{#if demandePending.statut_souhaite && demandePending.batiment_nom_souhaite} + {/if}
					{#if demandePending.batiment_nom_souhaite}
						{$t('déménagement vers {batiment}', { batiment: demandePending.batiment_nom_souhaite })}
					{/if}
					<span class="etat-demande">
						<Badge teinte={STATUT_DEMANDE_BADGE[demandePending.statut_demande]}>
							{$t(STATUT_DEMANDE_LABEL[demandePending.statut_demande])}
						</Badge>
					</span>
				</EncartAvertissement>
			</div>
		{:else}
			<button
				class="btn btn-outline btn-sm bloc-demande"
				on:click={() => (showDemandeForm = !showDemandeForm)}
			>
				{showDemandeForm ? $t('Annuler') : $t('✏️ Demander une modification (profil / bâtiment)')}
			</button>
		{/if}

		{#if showDemandeForm && !demandePending}
			<div class="demande-form bloc-demande">
				<p class="aide intro-demande">
					{$t(
						"Les modifications du profil d'utilisateur et du bâtiment sont soumises à validation du conseil syndical.",
					)}
				</p>
				<!--  Des pastilles, libellés lus dans `#lib/roles` (#1329) : ils étaient
				      recopiés ici. -->
				<ChoixPastilles
					options={STATUTS_DEMANDABLES.map((v) => ({ val: v, label: $t(LIBELLES_STATUT[v]) }))}
					bind:valeur={demandeStatut}
					tous={$t('Inchangé')}
					libelle={$t("Nouveau profil d'utilisateur")}
					libelleVisible
					defilante={false}
				/>
				<div class="field">
					<label for="dm-bat">{$t('Bâtiment souhaité')}</label>
					<select id="dm-bat" bind:value={demandeBatimentId}>
						<option value={null}>— {$t('Inchangé')} —</option>
						{#each batiments as bat (bat.id)}
							<option value={bat.id}>{$t('Bât. {numero}', { numero: bat.numero })}</option>
						{/each}
					</select>
				</div>
				<div class="field">
					<label for="dm-motif">{$t('Motif / justification')}</label>
					<textarea
						id="dm-motif"
						rows="2"
						bind:value={demandeMotif}
						placeholder={$t('Expliquez brièvement…')}></textarea>
				</div>
				<div class="form-actions">
					<button
						class="btn btn-primary btn-sm"
						disabled={savingDemande}
						on:click={soumettreDemandeModif}
					>
						{savingDemande ? $t('Envoi…') : $t('Envoyer la demande')}
					</button>
				</div>
			</div>
		{/if}

		<!-- Historique des demandes -->
		<HistoriqueDemandes {demandes} chargement={demandesLoading} statutLabels={LIBELLES_STATUT} />
	</section>

	{#if $currentUser}
		<MonArrivee statut={$currentUser.statut ?? ''} bind:arrivee />
	{/if}

	<DemarcheArrivant {batiments} bind:arrivee />

	<ChangementMotDePasse />

	<!-- ── Passkeys : une autre façon d'entrer, facultative (#3775) ────────── -->
	{#if !$modeDemoStore}
		<MesPasskeys />
		<MesIdentites />
	{/if}

	<!-- ── La saisie d'une affaire, pour tous mes appareils (#2595) ────────── -->
	<ChoixSaisieAffaire />

	<!-- ── La langue de l'interface, pour tous mes appareils (#3299) ─────── -->
	<ChoixLangue />

	<!-- ── Le thème de cet appareil (#2174, S5) ───────────────────────────── -->
	<ChoixTheme />

	<!-- ── Mes TV : appairer, voir, retirer (#3182) ───────────────────────── -->
	<MesTelevisions />

	<!-- ── Ce que j'affiche, ce que je reçois ──────────────────────────────── -->
	<PreferencesAffichageNotifs
		valeurs={valeursNotifs}
		{heritees}
		autresParCourriel={$currentUser?.regle_autres_batiments_mail ?? false}
		bind:restreindre={restreindreAMesBatiments}
		onSave={saveNotifs}
	/>

	<!-- ── Les personnes dont je masque ce qu'elles publient (#2861) ───────── -->
	<PersonnesMasquees />

	<!-- ── RGPD — extrait dans `DroitsRgpd` le 22/09/2026 (modularité) ── -->
	<DroitsRgpd />
</div>

<style>
	/*  `.section-title` : la charte porte tout (composants.css). Retiree le 28/08/2026 (#607). */
	.demande-form {
		background: var(--color-neutre-fond);
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		padding: 1rem;
	}
	.carte-profil {
		margin-bottom: 1.5rem;
	}
	.bloc-demande {
		margin-top: 1rem;
	}
	.etat-demande {
		margin-left: 0.5rem;
	}
	.intro-demande {
		margin-bottom: 0.75rem;
	}
</style>
