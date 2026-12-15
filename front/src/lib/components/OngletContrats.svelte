<!--
  L'onglet « Contrats » de la page des prestataires — extrait le 01/10/2026
  (#779), la page passait 788 lignes. Il possède tout ce qu'il affiche : la
  création, la correction dans la carte, les documents, la synthèse ✨ et la
  notation d'un contrat. La page garde le chargement des listes et le bouton
  « Nouveau contrat » de son en-tête, qui appelle `basculerCreation`.

  📦 Les contrats rangés ont leur écran depuis le 02/10/2026 (#1538) : la section
  Archives sous la liste, par `ListeEtArchives`. L'onglet les charge lui-même
  (`contratsArchives()`) ; les décomptes d'échéance ne portent que sur les
  contrats courants — un contrat rangé n'a plus de visite à faire.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { perimetreDefautListe } from '#lib/perimetres/index.ts';
	import { archiverPuis, confirmer } from '#lib/confirmation.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { supprimerDocument } from '#lib/gestes-document.ts';
	import { attacherApres } from '#lib/fichiers.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { essayer } from '#lib/chargement.ts';
	import { basculer } from '#lib/accordeon.ts';
	import {
		prestataires as prestApi,
		documents as docsApi,
		type ContratEntretien,
		type Document,
		type Notation,
		type Prestataire,
	} from '#lib/api/index.ts';
	import { estModerateur } from '#lib/stores/auth.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { contratDepuis, contratVierge } from '#lib/prestataires.ts';
	import { groupesParEquipement } from '#lib/equipements.ts';
	import { equipementsStore } from '#lib/stores/equipements.ts';
	import { nombreOuNull } from '#lib/utils.ts';
	import CarteContrat from '#lib/components/CarteContrat.svelte';
	import FormulaireContrat from '#lib/components/FormulaireContrat.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import IntertitreGroupe from '#lib/components/IntertitreGroupe.svelte';
	import ListeEtArchives from '#lib/components/ListeEtArchives.svelte';

	export let prestataires: Prestataire[] = [];
	export let contrats: ContratEntretien[] = [];
	export let notations: Notation[] = [];
	/** La boîte de création est ouverte — lue par le bouton de l'en-tête. */
	export let creationOuverte = false;

	//  Un seul contrat déplié à la fois (`#lib/accordeon`) : c'était un `Set`
	//  remis à un élément, déclaré en exception jusqu'au 01/10/2026 (#779).
	let ouvert: number | null = null;
	let submitting = false;

	// ── Formulaire ────────────────────────────────────────────────
	/**  Documents choisis avant que le contrat existe (#921) — vidés à chaque
	 *   fermeture, sinon ils s'attacheraient au contrat SUIVANT. */
	let contratFichiersEnAttente: File[] = [];
	let editContratId: number | null = null;

	//  La forme du formulaire vit dans `#lib/prestataires` : elle était énumérée
	//  TROIS fois ici — déclaration, remise à zéro, édition —, si bien qu'ajouter
	//  un champ demandait de le poser aux trois endroits.
	let contratForm = contratVierge(perimetreDefautListe());

	// ── Documents ─────────────────────────────────────────────────
	//  Chaque `DocumentsRattaches` porte son propre envoi (#370) ; il ne reste ici
	//  que la liste, qui appartient à l'onglet puisque c'est lui qui l'affiche.
	//
	//  🔴 Lue au DÉPLIAGE d'une carte, ou à l'ouverture de sa correction, jamais à
	//  l'ouverture de l'onglet (#3483) : l'onglet demandait la liste de CHAQUE
	//  contrat — courants et archivés — pour la seule capsule « 📄 N » des cartes
	//  repliées. Ce nombre est servi avec le contrat (`nb_documents`), compté par
	//  l'API comme la liste le serait (`utils/selection_documents`).
	let contratDocsMap: Record<number, Document[]> = {};
	/** Les lectures parties et pas encore revenues — une seule par contrat. */
	const enLecture: Record<number, boolean> = {};

	/** Les contrats rangés — `archivee` vient du serveur (`REGLES["contrat"]`) ;
	 *  `null` tant qu'ils ne sont pas lus. La page les lit avec ses listes quand
	 *  elle s'ouvre sur cet onglet (#1845) ; sinon l'onglet les demande. */
	export let archives: ContratEntretien[] | null = null;
	$: rangees = archives ?? [];

	// ── Échéances des contrats ────────────────────────────────────
	//  🔴 L'onglet « Visites » lisait ces mêmes contrats dans un écran à part
	//  (#603). Une visite n'est pas un objet : c'est la PROCHAINE ÉCHÉANCE d'un
	//  contrat, et elle avait deux définitions qui ne donnaient pas la même
	//  réponse — ici `prochaine_visite`, une date posée à la main ; dans le
	//  calendrier, `frequence_type` réparti sur les mois de l'exercice. Le
	//  décompte reste, l'écran séparé part.
	//
	//  Le retard d'une visite est SERVI par l'API (`en_retard`, #2507) : le jour même
	//  n'en est pas un (`echeance_contrat.visite_en_retard`).
	$: echeancesEnRetard = contrats.filter((c) => c.en_retard);
	$: echeancesAVenir = contrats.filter((c) => c.prochaine_visite && !c.en_retard);
	$: contratsSansEcheance = contrats.filter((c) => !c.prochaine_visite);

	/**  Les contrats d'un groupe, la prochaine échéance d'abord.
	 *
	 *   ⚠️ Sans échéance = en FIN de liste, jamais en tête : `null` se compare mal
	 *   et un tri naïf les aurait remontés devant les retards. */
	function parEcheance(liste: ContratEntretien[]): ContratEntretien[] {
		return [...liste].sort((a, b) => {
			if (!a.prochaine_visite && !b.prochaine_visite) return 0;
			if (!a.prochaine_visite) return 1;
			if (!b.prochaine_visite) return -1;
			return a.prochaine_visite < b.prochaine_visite ? -1 : 1;
		});
	}

	/**  Les documents d'un contrat, lus une fois — la carte d'un contrat rangé
	 *   montre les siens comme une autre. Un échec se dit : la liste vide d'une
	 *   carte dépliée passerait pour « aucun document ». */
	async function chargerDocsDe(contratId: number) {
		if (contratId in contratDocsMap || enLecture[contratId]) return;
		enLecture[contratId] = true;
		const [docs, erreur] = await essayer(docsApi.list(undefined, contratId), null);
		delete enLecture[contratId];
		if (docs) contratDocsMap = { ...contratDocsMap, [contratId]: docs };
		else toast('error', erreur);
	}
	$: if (ouvert !== null) chargerDocsDe(ouvert);
	$: if (editContratId !== null) chargerDocsDe(editContratId);

	onMount(async () => {
		//  Sans message : un échec laisse simplement la section absente.
		if (archives === null) [archives] = await essayer(prestApi.contratsArchives(), []);
	});

	function resetContratForm() {
		contratForm = contratVierge(perimetreDefautListe());
		editContratId = null;
		avertirLecteursDesNotes = false;
	}

	//  Ferme les deux enveloppes — une seule est ouverte à la fois.
	function closeContratForm() {
		creationOuverte = false;
		editContratId = null;
		contratFichiersEnAttente = []; //  sinon ils iraient au contrat suivant
		resetContratForm();
	}

	/** Le geste du bouton « Nouveau contrat » de l'en-tête de la page. */
	export function basculerCreation() {
		if (creationOuverte) {
			closeContratForm();
			return;
		}
		resetContratForm();
		creationOuverte = true;
	}

	/**  🔴 Le geste ✨ ouvre la CORRECTION, il n'en invente pas une seconde.
	 *
	 *   La proposition remplit le champ « Synthèse » du formulaire d'édition —
	 *   celui du crayon, le même composant, le même bouton Enregistrer. Écrire un
	 *   cadre à part aurait donné deux formulaires pour un seul objet, et deux
	 *   endroits où la règle d'enregistrement aurait divergé.
	 *
	 *   ⚠️ RIEN n'est enregistré : « Annuler » referme, et le contrat garde sa
	 *   synthèse d'origine. C'est la décision 03 du 11/09/2026 — le risque devient
	 *   nul, et améliorer une synthèse bâclée reste possible. */
	let syntheseEnCoursId: number | null = null;
	/** La correction ouverte porte une synthèse appuyée sur un document que le conseil
	 *  ne lit pas (`s_appuie_sur_reserve`, dit par le SERVEUR) : on avertit avant
	 *  d'enregistrer — décision du 14/12/2026, on n'interdit pas. */
	let avertirLecteursDesNotes = false;

	async function synthetiserContrat(c: ContratEntretien) {
		syntheseEnCoursId = c.id;
		try {
			const { synthese, s_appuie_sur_reserve } = await prestApi.synthetiserContrat(c.id);
			startEditContrat({ ...c, notes: synthese });
			avertirLecteursDesNotes = s_appuie_sur_reserve;
			toast('info', $t('Synthèse proposée — relisez-la avant d’enregistrer'));
		} catch (e) {
			//  ⚠️ Le message vient du serveur : il dit POURQUOI (clé refusée, délai
			//  dépassé, quota). Un « Erreur » générique laisserait chercher.
			toast('error', messageErreur(e, $t('La rédaction n’a pas abouti')));
		} finally {
			syntheseEnCoursId = null;
		}
	}

	function startEditContrat(c: ContratEntretien) {
		contratForm = contratDepuis(c, perimetreDefautListe(), c.equipement_effectif);
		editContratId = c.id;
		creationOuverte = false;
		avertirLecteursDesNotes = false;
	}

	async function saveContrat() {
		if (!contratForm.libelle || !contratForm.prestataire_id) {
			toast('error', $t('Libellé et prestataire obligatoires'));
			return;
		}
		//  « Modifier » rend le formulaire tel quel : rien ne part.
		const avertissement = {
			titre: $t('Description lisible par le conseil syndical'),
			message: $t(
				'Cette synthèse s’appuie sur un document réservé à l’administration, ou le cite. La description d’un contrat est lisible par le conseil syndical.',
			),
			libelleAnnuler: $t('Modifier'),
		};
		if (avertirLecteursDesNotes && !(await confirmer(avertissement))) return;
		submitting = true;
		//  « autre » prend la spécialité du prestataire AU SERVEUR, qui enregistre
		//  (`prestataires._resoudre_equipement`, #2507) : l'app iOS passe par lui aussi.
		const payload = {
			...contratForm,
			prestataire_id: Number(contratForm.prestataire_id),
			duree_initiale_valeur: nombreOuNull(contratForm.duree_initiale_valeur),
			duree_initiale_unite: contratForm.duree_initiale_valeur
				? contratForm.duree_initiale_unite
				: null,
			frequence_type: contratForm.frequence_type || null,
			frequence_valeur: nombreOuNull(contratForm.frequence_valeur),
			prochaine_visite: contratForm.prochaine_visite || null,
			//  Le renvoi ne voyage JAMAIS sans sa date : le serveur le refuse, et le
			//  champ n'est proposé qu'une fois la résiliation saisie.
			resilie_le: contratForm.resilie_le || null,
			remplace_par_id: contratForm.resilie_le ? nombreOuNull(contratForm.remplace_par_id) : null,
		};
		//  🔴 Lu AVANT la fermeture, qui remet `editContratId` à `null`. Le message
		//  le lisait après : une modification annonçait donc « Contrat créé ».
		const etaitUneModification = editContratId !== null;
		await tenter(
			async () => {
				if (editContratId) {
					await prestApi.updateContrat(editContratId, payload);
				} else {
					const cree = await prestApi.createContrat(payload);
					await attacherApres('contrat', cree?.id, contratFichiersEnAttente, $t('Contrat créé'));
				}
				contrats = await prestApi.contrats();
				closeContratForm();
			},
			etaitUneModification ? $t('Contrat modifié') : $t('Contrat créé'),
		);
		submitting = false;
	}

	async function rechargerDocs(contratId: number) {
		contratDocsMap = { ...contratDocsMap, [contratId]: await docsApi.list(undefined, contratId) };
	}

	//  Le geste est partagé (`#lib/gestes-document`) ; la liste se recharge.
	const deleteDoc = (contratId: number, docId: number) =>
		supprimerDocument(docId, $t('Ce document'), () => rechargerDocs(contratId));

	/** 📦 Ranger (`true`) ou ressortir (`false`) un contrat — un geste, un mot. */
	async function archiver(id: number, archivee: boolean) {
		const libelle = [...contrats, ...rangees].find((c) => c.id === id)?.libelle ?? '';
		await archiverPuis(
			$t('Le contrat « {libelle} »', { libelle }),
			$t('les Archives'),
			archivee,
			async () => {
				await prestApi.archiverContrat(id, archivee);
				[contrats, archives] = await Promise.all([
					prestApi.contrats(),
					prestApi.contratsArchives(),
				]);
			},
		);
	}
</script>

<!--  🔴 CE BLOC NE SERT QU'À LA CRÉATION (corrigé le 10/09/2026).

      Il gouvernait les deux gestes (`contratFormOuvert || editContratId`) tant
      que la correction se rendait ici. Elle a déménagé DANS la carte le matin
      même — et ce bloc-ci est resté ouvert sur la même condition : deux boîtes
      « Modifier le contrat » apparaissaient à l'écran en même temps, celle-ci
      en tête de liste et celle de la carte plus bas, et sa `cle` ramenait la
      page en haut.

      ⚠️ C'est la régression de #356 dans sa forme la plus banale : on DÉPLACE
      un rendu et on oublie de retirer l'ancien. `lint:geste-edition` ne
      pouvait pas la voir — sa règle B compte les rendus d'un formulaire
      FICHIER PAR FICHIER, et l'extraction venait justement d'en mettre un dans
      un second fichier. Un contrôle dont la portée est le fichier devient
      aveugle le jour où l'on découpe.

      La création reste ici, en tête de liste : elle ne corrige aucun objet,
      elle n'a donc pas de place à prendre — et pas de `cle` non plus, le geste
      qui l'ouvre étant juste au-dessus. -->
{#if creationOuverte}
	<FormulaireCreation titre={$t('Nouveau contrat')}>
		<FormulaireContrat
			bind:contratForm
			{prestataires}
			contratsProposes={contrats}
			contratId={null}
			documents={[]}
			bind:fichiersEnAttente={contratFichiersEnAttente}
			onSupprimer={deleteDoc}
			onAjoute={rechargerDocs}
			{submitting}
			onAnnuler={closeContratForm}
			onEnregistrer={saveContrat}
		/>
	</FormulaireCreation>
{/if}

<!--  Synthèse — les trois décomptes viennent de l'onglet « Visites » retiré
      (#603). Ils portent sur les MÊMES contrats qu'il lisait ; ils sont
      seulement rendus là où vivent les contrats. -->
<div class="contrats-summary">
	<span class="contrats-summary-count">
		{$tn('{n} contrat actif', '{n} contrats actifs', contrats.length)}
	</span>
	{#if echeancesEnRetard.length > 0}
		<span class="badge echeance-badge echeance-badge--retard">
			⚠️ {$tn('{n} visite en retard', '{n} visites en retard', echeancesEnRetard.length)}
		</span>
	{/if}
	{#if echeancesAVenir.length > 0}
		<span class="badge echeance-badge echeance-badge--ok">
			🗓 {$t('{n} à venir', { n: echeancesAVenir.length })}
		</span>
	{/if}
	{#if contratsSansEcheance.length > 0}
		<span class="badge echeance-badge">
			{$t('{n} sans échéance', { n: contratsSansEcheance.length })}
		</span>
	{/if}
</div>

<!-- Groupé par spécialité du prestataire -->
{#if contrats.length === 0 && rangees.length === 0}
	<div class="empty-state card">
		<h3>{$t('Aucun contrat')}</h3>
		<p>{$t('Ajoutez le premier contrat via le bouton ci-dessus.')}</p>
	</div>
{:else}
	<!--  Le même rendu, deux fois : les contrats courants, puis les Archives
	      repliées sous la liste — `items` est la seule différence. -->
	<ListeEtArchives
		liste={[...contrats, ...rangees]}
		titreVideCourant={$t('Aucun contrat actif')}
		messageVideCourant={$t('Les contrats archivés sont rangés dans les Archives, ci-dessous.')}
		let:items
	>
		{#each groupesParEquipement( items.map((c) => c.equipement_effectif), $equipementsStore ) as specGroup (specGroup.val)}
			<IntertitreGroupe libelle={specGroup.label} />
			{#each parEcheance(items.filter((c) => c.equipement_effectif === specGroup.val)) as c (c.id)}
				{@const contrat = c}
				{@const prest = prestataires.find((p) => p.id === c.prestataire_id)}
				<CarteContrat
					{contrat}
					archive={c.archivee}
					{prest}
					expanded={ouvert === c.id}
					enRetard={!c.archivee && c.en_retard}
					documents={contratDocsMap[contrat.id] ?? []}
					nbDocuments={contratDocsMap[contrat.id]?.length ?? contrat.nb_documents ?? 0}
					peutModifier={$estModerateur}
					{editContratId}
					bind:contratForm
					{prestataires}
					contratsProposes={contrats}
					{submitting}
					onBasculer={(id) => (ouvert = basculer(ouvert, id))}
					onModifier={startEditContrat}
					onSynthetiser={synthetiserContrat}
					{syntheseEnCoursId}
					onArchiver={archiver}
					onSupprimerDoc={deleteDoc}
					onAjouteDoc={rechargerDocs}
					onAnnuler={closeContratForm}
					onEnregistrer={saveContrat}
					onNotee={(n) => (notations = [n, ...notations])}
				/>
			{/each}
		{/each}
	</ListeEtArchives>
{/if}

<style>
	.contrats-summary {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	.contrats-summary-count {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
	}

	/*  Les trois décomptes d'échéance, repris de l'onglet « Visites » retiré. */
	.echeance-badge {
		font-size: var(--fs-sm);
	}
	.echeance-badge--retard {
		color: var(--color-danger);
		border-color: var(--color-danger);
	}
	.echeance-badge--ok {
		color: var(--color-primary);
		border-color: var(--color-primary);
	}
</style>
