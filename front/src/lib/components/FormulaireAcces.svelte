<!--
  **Enregistrer ou corriger un accès** — un badge Vigik, une télécommande.

  ## Pourquoi ce composant (14/09/2026, #953)

  L'écran du parc était en lecture seule depuis le 06/09 (#805). Les gestes ont
  été demandés en priorité haute — *« l'export, la suppression, l'ajout ou la
  modification d'un vigik / télécommande n'est pas (encore) possible »* — et le
  formulaire vit ici plutôt que dans la table : une table qui porte son
  formulaire dépasse le plafond de modularité au premier champ ajouté, et un
  formulaire est un objet à part entière (`Formulaire*.svelte`, quinze fois dans
  ce dépôt).

  ## Ce qu'il ne décide pas

  Il ne choisit ni son cadre ni sa place : l'écran appelant le fait, parce que
  c'est lui qui sait si l'on crée (en tête de liste) ou si l'on corrige (à la
  place de la ligne). C'est la règle de `ux-patterns` §14 ter, et la distinction
  que `CadreFormulaire` porte pour les six formulaires qui la connaissent.

  ⚠️ Il ne compose pas non plus le libellé d'un périmètre : `PerimetrePicker` à
  la saisie, `BadgePerimetre` à la lecture. Un troisième rendu du même objet
  serait la divergence de demain.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import CadreFormulaire from '#lib/components/CadreFormulaire.svelte';
	import PerimetrePicker from '#lib/components/PerimetrePicker.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import SectionFormulaire from '#lib/components/SectionFormulaire.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import { libelleLotPourBadge, lotsPourBadge, type LotPourBadge } from '#lib/imports-acces.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import ChampEnMain from '#lib/components/ChampEnMain.svelte';
	import ChampsPersonneExterieure from '#lib/components/ChampsPersonneExterieure.svelte';
	import { ACCES } from '#lib/entites/acces.ts';
	import { COMMENTAIRE_ACCES_MAX, STATUT_ACCES_OPTIONS } from '#lib/types-acces.ts';
	import { sectionPresente, type Etat } from '#lib/entites/types.ts';
	import { pliageDe, requisDe } from '#lib/pliage.ts';
	import { acces as apiAcces, type ChoixAcces, type PorteProposee } from '#lib/api/acces.ts';
	import { perimetreLabelUn } from '#lib/perimetres/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import {
		DETENTEURS_ACCES,
		DETENTEURS_CORRECTION,
		saisieIncomplete,
		type BailEnMain,
		type SaisieAcces,
	} from '#lib/saisie-acces.ts';
	import { t } from '#lib/i18n/index.ts';

	const dispatch = createEventDispatcher<{ annule: void; enregistre: void }>();

	/** Les deux types d'accès — la liste vient de l'écran, qui la tient du serveur. */
	//  ⚠️ `readonly` : la liste vient d'un `as const` de l'écran appelant, et
	//  exiger un tableau mutable l'obligerait à en faire une copie — pour une
	//  liste que ce composant ne modifie jamais.
	export let types: readonly { val: string; label: string }[] = [];
	/** Les comptes de la copropriété — pour dire qui a l'objet en main. */
	export let porteurs: { id: number; affiche: string }[] = [];
	/** Les baux de la résidence : leur locataire peut l'avoir en main, inscrit ou non (#3958). */
	export let baux: BailEnMain[] = [];
	/**  Les prestataires du carnet d'entretien (18/12/2026) : le ménage, l'ascensoriste
	 *   détiennent des badges sans lot ni compte. */
	export let prestataires: { id: number; nom: string }[] = [];
	/**  🔴 Les lots, avec le copropriétaire que le fichier leur donne (#1194) :
	 *   un badge appartient au LOT, et ses porteurs s'en déduisent. */
	export let lots: LotPourBadge[] = [];

	/**  🔒 Ce que chaque type d'accès a le droit d'ouvrir, servi par le serveur.
	 *
	 *   ⚠️ Indexé par la clé du TYPE, et relu à chaque changement de type : la
	 *   rangée de pastilles suit alors la pastille de type, dans le même écran.
	 *   Un badge qui change de nature ne garde pas les portes de l'autre. */
	export let choixAcces: Record<string, ChoixAcces> = {};

	/**  L'objet en cours de saisie, lié en deux sens : l'écran porte son cycle.
	 *
	 *   ⚠️ `perimetre_cible` vide veut dire **« on ne sait pas »**, pas « toute la
	 *   copropriété ». Le serveur le distingue : champ absent ⇒ il déduit le
	 *   bâtiment ; liste vide ⇒ il respecte le vide. Une valeur généreuse par
	 *   défaut sur un droit d'accès se lirait comme une décision. */
	export let saisie: SaisieAcces;

	/** `true` quand on corrige : le TYPE ne se change plus, il identifie l'objet. */
	export let modeEdition = false;
	//  L'état du cadre, dérivé du geste : c'est lui que lit la déclaration.
	$: etat = (modeEdition ? 'edition' : 'creation') as Etat;
	export let enregistrement = false;
	/**  Ce qui identifie l'objet corrigé — relayé à `FormulaireCreation`, qui
	 *   ramène le formulaire à l'écran s'il en est sorti. Inutile en édition
	 *   dans la ligne : rien n'a bougé. */
	export let cle: unknown = undefined;
	/** `false` quand le formulaire s'ouvre DANS une ligne : pas de cadre imbriqué. */
	export let encadre = true;

	//  Un lot OU un détenteur (#1194) — ou, seul, un prestataire (`#lib/saisie-acces`).
	$: incomplet = saisieIncomplete(saisie);
	$: parPrestataire = saisie.detenteur === 'prestataire';
	$: parPersonne = saisie.detenteur === 'personne';
	//  Les lots de la nature du badge d'abord : l'appartement pour un Vigik,
	//  le parking pour une télécommande — ce que dit le serveur (`types_lot`).
	$: natureLot = saisie.type === 'vigik' ? 'appartement' : 'parking';
	$: lotsTries = lotsPourBadge(lots, natureLot);
	//  ⚠️ `?? null` et non `?? []` : `null` dit « on ne restreint pas » — le temps
	//  que la liste arrive du serveur, le sélecteur reste celui de partout
	//  ailleurs. Une liste vide dirait « rien n'est possible », et l'écran
	//  paraîtrait cassé pendant le chargement.
	$: choixDuType = choixAcces[saisie.type];
	$: accesAutorises = choixDuType?.codes ?? null;
	//  L'aide se règle sur ce que le SERVEUR dit du type, jamais sur son nom :
	//  dire « il est déduit du lot » d'une télécommande décrirait un autre écran
	//  que celui qu'on a sous les yeux.
	$: accesSuitLeLot = choixDuType?.suit_le_lot ?? true;

	//  🔴 Les portes que les lots justifient (#2217) — une PROPOSITION : elle ne
	//  coche rien d'elle-même, le conseil la REPREND d'un geste, la retranche dans
	//  le sélecteur, et c'est l'enregistrement qui décide. Une porte physique ne
	//  s'ajoute jamais sur une dérivation (« proposer, jamais poser »).
	let proposition: PorteProposee[] = [];
	let demande = '';
	async function proposer(suitLeLot: boolean, porteurId: number | null, lotId: number | null) {
		const cleDemande = `${suitLeLot}|${porteurId}|${lotId}`;
		demande = cleDemande;
		if (!suitLeLot || (!porteurId && !lotId)) {
			proposition = [];
			return;
		}
		try {
			const lue = await apiAcces.portesProposees(porteurId, lotId);
			if (demande === cleDemande) proposition = lue; // la dernière demande gagne
		} catch {
			proposition = []; // une proposition absente ne bloque aucun geste
		}
	}
	$: enStock = saisie.detenteur === 'stock';
	$: proposer(accesSuitLeLot && !parPrestataire && !enStock, saisie.porteur_id, saisie.lot_id);
	$: dejaRepris =
		proposition.length > 0 && proposition.every((p) => saisie.perimetre_cible.includes(p.code));
	function reprendre() {
		saisie.perimetre_cible = [
			...saisie.perimetre_cible,
			...proposition.map((p) => p.code).filter((c) => !saisie.perimetre_cible.includes(c)),
		];
	}
</script>

<!--  🔴 LE CADRE EST POSÉ ICI, parce que ce composant CONNAÎT le geste
      (`modeEdition`). C'est la règle de `ux-patterns` §14, et ce que
      `lint:formulaires` vérifie — un écran qui poserait le cadre devrait
      monter deux fois le même formulaire avec les mêmes props, et les deux
      copies divergeraient au premier champ ajouté. -->
<CadreFormulaire
	edition={modeEdition}
	titre={$t(modeEdition ? ACCES.libelleModifier : ACCES.libelleNouveau)}
	{encadre}
	{cle}
	on:fermer={() => dispatch('annule')}
>
	<!--  🔴 L'ORDRE DU CADRE (arbitré le 27/09/2026, #1329) — Code (titre) · Type
	      (nature) · État (suivi) · Accès (périmètre) · Affaire liée · Lot et
	      porteur (au nom de). Il suivait jusque-là un ordre propre à l'écran
	      (« ce qui identifie l'objet d'abord ») : la déclaration `ACCES` dit
	      désormais les correspondances, et `lint:etats` / `lint:ordre-sections`
	      tiennent l'ordre. Les champs ne changent pas, seulement leur rang. -->
	{#if sectionPresente(ACCES, etat, 'titre')}
		<SectionFormulaire
			titre={$t('Code')}
			requis={requisDe(ACCES, 'titre')}
			pliable={pliageDe(ACCES, 'titre')}
			rempli={!!saisie.code.trim()}
			pour="acces-code"
			premiere
		>
			<div class="field champ-large">
				<input
					id="acces-code"
					type="text"
					bind:value={saisie.code}
					placeholder={$t('4521, 417D5927…')}
				/>
				<span class="aide">{$t("La référence gravée sur l'objet, telle qu'elle s'y lit.")}</span>
			</div>
		</SectionFormulaire>
	{/if}

	{#if sectionPresente(ACCES, etat, 'nature')}
		<SectionFormulaire
			titre={$t('Type')}
			requis={requisDe(ACCES, 'nature')}
			pliable={pliageDe(ACCES, 'nature')}
			rempli={!!saisie.type}
		>
			<!--  ⚠️ `tous={false}` : `ChoixPastilles` propose « Tous » par défaut, ce
			      qui a du sens pour un FILTRE et aucun pour une saisie — un accès est
			      d'un type ou de l'autre. La prop existe justement pour cela. -->
			<ChoixPastilles
				options={types.map((o) => ({ ...o, label: $t(o.label) }))}
				bind:valeur={saisie.type}
				tous={false}
			/>
		</SectionFormulaire>
	{/if}

	{#if sectionPresente(ACCES, etat, 'suivi')}
		<SectionFormulaire
			titre={$t('État')}
			requis={requisDe(ACCES, 'suivi')}
			pliable={pliageDe(ACCES, 'suivi')}
			rempli={!!saisie.statut}
		>
			<!--  Les états d'un accès, libellé compris, viennent de `#lib/types-acces`
			      (#1575). Trois valeurs : sous le seuil des listes courtes, donc des
			      pastilles (`ux-patterns` §0). -->
			<ChoixPastilles
				options={STATUT_ACCES_OPTIONS.map((o) => ({ ...o, label: $t(o.label) }))}
				bind:valeur={saisie.statut}
				tous={false}
			/>
			<p class="aide">
				{$t(
					"Un badge perdu ou suspendu reste dans le parc : c'est ce qui permet de savoir qu'il circule. Seul un administrateur peut retirer une ligne saisie par erreur.",
				)}
			</p>
		</SectionFormulaire>
	{/if}

	<!--  🔹 L'accès EST un périmètre, et se saisit donc comme tous les autres.
	      Facultatif (déduit du lot) : plié, et rouvert d'office s'il porte déjà
	      une valeur. -->
	{#if sectionPresente(ACCES, etat, 'perimetre')}
		<SectionFormulaire
			titre={$t('Accès')}
			idTitre="acces-perimetre-titre"
			pliable={pliageDe(ACCES, 'perimetre')}
			valeurModifiee={saisie.perimetre_cible.length > 0 || saisie.exception_cs}
			resume={saisie.perimetre_cible.length
				? $t('{n} lieu(x)', { n: saisie.perimetre_cible.length })
				: parPrestataire
					? $t('à choisir')
					: accesSuitLeLot
						? $t('déduit du lot')
						: $t('ses accès fixes')}
		>
			<PerimetrePicker
				bind:value={saisie.perimetre_cible}
				titre=""
				requis={false}
				codesAutorises={accesAutorises}
			/>
			<!--  🔒 Les choix sont RESTREINTS par type (15/09/2026) : un badge ne
			      commande pas un local à poubelles. La liste vient du serveur, qui
			      l'oppose aussi à la requête — l'écran propose, il ne protège pas. -->
			{#if accesSuitLeLot && !parPrestataire && proposition.length}
				<div class="proposition" aria-live="polite">
					<p class="proposition-titre">{$t('Ce que ses lots justifient')}</p>
					<ul>
						{#each proposition as porte (porte.code)}
							<li>
								<strong>{perimetreLabelUn(porte.code)}</strong>{SEPARATEUR.tiret}{porte.raison}
							</li>
						{/each}
					</ul>
					<button
						type="button"
						class="btn btn-outline btn-sm"
						on:click={reprendre}
						disabled={dejaRepris}
					>
						{dejaRepris ? $t('Proposition reprise') : $t('Reprendre la proposition')}
					</button>
				</div>
			{/if}
			<p class="aide">
				{#if parPrestataire}
					{$t(
						"Ce que le badge du prestataire ouvre, choisi par le conseil : rien ne se déduit, il n'a pas de lot. Un Vigik actif qui ouvre un bâtiment reçoit aussi d'office les accès fixes des badges, réglés dans Admin › Copropriété › Périmètres.",
					)}
				{:else if accesSuitLeLot}
					{$t(
						"Ce que le badge ouvre. Laissé vide à la création, il est déduit : le ou les bâtiments des lots du porteur. Actif, il reçoit aussi d'office les accès fixes des badges, réglés dans Admin › Copropriété › Périmètres, et la copropriété entière s'enregistre bâtiment par bâtiment. La proposition ne coche rien d'elle-même : reprise, elle se retranche dans la liste avant d'enregistrer.",
					)}
				{:else}
					{$t(
						'Ce que la télécommande ouvre. Laissé vide, elle reçoit les accès fixes des télécommandes, réglés dans Admin › Copropriété › Périmètres.',
					)}
				{/if}
			</p>
			<!--  L'exception du conseil (18/12/2026) : l'objet s'écarte EXPRÈS de la règle de
			      la copropriété. Les accès fixes ne s'y ajoutent plus d'office, et le constat
			      le range parmi les exceptions au lieu de le signaler. -->
			<label class="field case">
				<input type="checkbox" bind:checked={saisie.exception_cs} />
				{$t('Exception décidée par le conseil syndical')}
			</label>
			<p class="aide">
				{$t(
					"Ce qu'il ouvre n'est alors ni complété ni jugé sur la règle de la copropriété. Le motif se note dans le commentaire.",
				)}
			</p>
		</SectionFormulaire>
	{/if}

	{#if sectionPresente(ACCES, etat, 'description')}
		<!--  Deux textes, deux lecteurs (21/12/2026) : la note pour l'occupant, lue dans
		      « Mes lots & accès », et le commentaire du conseil, qui reste à lui seul. -->
		<SectionFormulaire
			titre={$t('Commentaire')}
			pour="acces-note-occupant"
			pliable={pliageDe(ACCES, 'description')}
			valeurModifiee={!!(saisie.commentaire.trim() || saisie.note_occupant.trim())}
			resume={saisie.commentaire.trim() || saisie.note_occupant.trim()
				? $t('renseigné')
				: $t('aucun')}
		>
			<div class="field champ-large">
				<label for="acces-note-occupant">{$t("Note pour l'occupant")}</label>
				<textarea
					id="acces-note-occupant"
					bind:value={saisie.note_occupant}
					maxlength={COMMENTAIRE_ACCES_MAX}
					rows="2"
					placeholder={$t("Ce qu'il ouvre depuis sa reprogrammation, où le rapporter…")}></textarea>
				<span class="aide">
					{$t(
						"Lue dans « Mes lots & accès » par les copropriétaires du lot et, s'il lui est remis, par le locataire. Elle parle du badge : elle reste quand il change de mains.",
					)}
				</span>
			</div>
			<div class="field champ-large">
				<label for="acces-commentaire">{$t('Commentaire du conseil')}</label>
				<textarea
					id="acces-commentaire"
					bind:value={saisie.commentaire}
					maxlength={COMMENTAIRE_ACCES_MAX}
					rows="3"
					placeholder={$t("Le motif d'une exception, une difficulté…")}></textarea>
				<span class="aide">
					{$t('Lu par le conseil syndical seul : le porteur ne le voit pas.')}
				</span>
			</div>
		</SectionFormulaire>
	{/if}

	<!--  Sans « Facultatif. » : l'absence d'étoile le dit (cadre R3). -->
	{#if sectionPresente(ACCES, etat, 'affaires_liees')}
		<SectionFormulaire
			titre={$t('Dossier lié')}
			pour="acces-affaire"
			pliable={pliageDe(ACCES, 'affaires_liees')}
			valeurModifiee={!!saisie.ticket_numero.trim()}
			resume={saisie.ticket_numero.trim() || $t('aucune')}
		>
			<div class="field champ-large">
				<input
					id="acces-affaire"
					type="text"
					bind:value={saisie.ticket_numero}
					placeholder={$t('TK-241422')}
				/>
				<span class="aide">
					{$t(
						"Le geste s'inscrit alors dans le fil de ce dossier. Un numéro inconnu refuse l'enregistrement plutôt que de perdre le lien en silence.",
					)}
				</span>
			</div>
		</SectionFormulaire>
	{/if}

	<!--  🔴 CHAQUE champ dans sa section (#1329) : Code, Lot, En main et Affaire
	      liée étaient posés à plat entre les sections — ils se lisaient comme
	      une partie de la section d'au-dessus. -->
	{#if sectionPresente(ACCES, etat, 'au_nom_de')}
		<SectionFormulaire
			titre={$t('Lot et porteur')}
			requis={requisDe(ACCES, 'au_nom_de')}
			pliable={pliageDe(ACCES, 'au_nom_de')}
			rempli={!incomplet}
		>
			<!--  Qui détient l'objet (18/12/2026) : un badge appartient à un lot, OU à un
			      prestataire — jamais aux deux : seul le choix retenu part au serveur (`corpsDeSaisie`). -->
			<ChoixPastilles
				options={(modeEdition ? DETENTEURS_CORRECTION : DETENTEURS_ACCES).map((o) => ({
					...o,
					label: $t(o.label),
				}))}
				bind:valeur={saisie.detenteur}
				tous={false}
				libelle={$t('Détenu par')}
				libelleDevant
			/>
			{#if parPrestataire}
				<label class="field champ-large">
					<span>{$t('Prestataire')}<EtoileRequis vide={!saisie.prestataire_id} /></span>
					<select bind:value={saisie.prestataire_id}>
						<option value={null}>{$t('— choisir un prestataire —')}</option>
						{#each prestataires as p (p.id)}
							<option value={p.id}>{p.nom}</option>
						{/each}
					</select>
					<span class="aide">
						{$t(
							"Le ménage, l'ascensoriste : ni lot ni compte. La fiche se crée dans le carnet d'entretien, onglet Prestataires ; personne n'est prévenu dans l'application.",
						)}
					</span>
				</label>
			{:else if saisie.detenteur === 'stock'}
				<p class="aide">
					{$t(
						'Il attend en réserve : ni lot, ni personne en main. Pour un Vigik, son bâtiment est celui qu’il ouvre, dans « Accès ».',
					)}
				</p>
			{:else}
				<label class="field champ-large">
					<span>
						{$t('Lot')}<EtoileRequis vide={!saisie.lot_id && (parPersonne || !saisie.porteur_id)} />
					</span>
					<select bind:value={saisie.lot_id}>
						<option value={null}>{$t('— aucun lot —')}</option>
						{#each lotsTries as l (l.id)}
							<option value={l.id}>{libelleLotPourBadge(l)}</option>
						{/each}
					</select>
					<span class="aide">
						{$t(
							'Le badge appartient au lot : tous ses copropriétaires en sont porteurs, conjoint compris.',
						)}
					</span>
				</label>

				<!--  La personne extérieure (#3777) a le badge du lot en main à la place d'un
				      compte : l'infirmière, le proche, l'artisan. -->
				{#if parPersonne}
					<ChampsPersonneExterieure bind:personne={saisie.personne} prefixe="acces-personne" />
				{:else}
					<ChampEnMain bind:saisie {porteurs} {baux} {lots} />
				{/if}
			{/if}
		</SectionFormulaire>
	{/if}

	<PiedFormulaire
		enCours={enregistrement}
		desactive={incomplet}
		soumission={false}
		on:annule={() => dispatch('annule')}
		on:enregistre={() => dispatch('enregistre')}
	/>
</CadreFormulaire>

<style>
	/*  La proposition des lots (#2217) : un encart qui se distingue du sélecteur —
	    ce qui est PROPOSÉ n'est pas ce qui est coché. */
	.proposition {
		margin: 0.5rem 0;
		padding: 0.6rem 0.75rem;
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
	}
	.proposition-titre {
		margin: 0 0 0.25rem;
		font-weight: 600;
	}
	.proposition ul {
		margin: 0 0 0.5rem;
		padding-left: 1.1rem;
	}
</style>
