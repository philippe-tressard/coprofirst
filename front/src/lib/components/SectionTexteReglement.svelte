<!--
  Ma résidence › Règlement — la section « Texte du règlement ».

  Arbitré à l'écran le 11/10/2026, maquette à l'appui : *« tu t'es écarté de la
  standardisation »*. La section avait son propre chargement de Markdown et sa
  liste d'actes à cocher ; elle n'a plus que ce que le site a déjà.

  | Lecteur | Ce qu'il voit |
  |---|---|
  | administration | la provenance, les noms protégés et les fichiers, en lecture ; le crayon ouvre le formulaire standard : **Provenance**, **Noms protégés** (un par ligne), l'objet **Pièces jointes** (`DocumentsRattaches`, dix fichiers, Markdown accepté — l'assistant lit tous les `.md`, bout à bout), puis Annuler et Enregistrer |
  | tous les autres, conseil compris | une phrase, et le lien vers le règlement publié dans la Fiche |

  ## Le crayon, puis Annuler et Enregistrer (arbitré sur maquette le 11/10/2026)

  *« il serait préférable d'avoir l'icône d'édition et les boutons Annuler et
  Enregistrer (standard UX) »* — la forme de la Fiche de la résidence : le
  crayon (`aria-pressed`, le mode se lit sur lui), `FormulaireCreation`, puis
  `PiedFormulaire`.

  ⚠️ **Annuler ne retire pas un fichier joint.** Comme dans les Fiches de Ma
  résidence, une pièce part au serveur dès qu'on la choisit et se retire d'une
  croix (`DocumentsRattaches`) ; Annuler et Enregistrer ne portent que la
  provenance et les noms protégés. Différer le dépôt changerait l'objet Pièces
  jointes de tout le site.

  Les noms protégés (14/12/2026) : une citation ne les montre qu'à
  l'administration (`utils/visibility/noms_proteges`). Ils ne partent que s'ils
  ont changé — le serveur retire les vides et les doublons, et rend la liste relue.

  La provenance complète « d'après … » sous chaque avis
  (`utils/question_reglement/provenance`).

  Le serveur tient la même frontière : la catégorie des fichiers est réservée à
  l'administration (`visibility.CATEGORIES_ADMIN_SEUL`), et seul l'admin reçoit
  `categorie_id` et `provenance` ; le lien, lui, est calculé pour CE lecteur
  (`lien_reglement`).
-->
<script lang="ts">
	import DocumentsRattaches from '#lib/components/DocumentsRattaches.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import ListeDocuments from '#lib/components/ListeDocuments.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import {
		documents as docsApi,
		reglement as reglementApi,
		type Document,
		type EtatReglement,
	} from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { supprimerDocument } from '#lib/gestes-document.ts';
	import { ACCEPT_FICHIERS_REGLEMENT, typesFichiersReglement } from '#lib/reglement.ts';
	import { isAdmin } from '#lib/stores/auth.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let etat: EtatReglement;
	/** Relit l'état de l'onglet — un fichier joint ou retiré change le texte lu. */
	export let onRecharger: () => Promise<void>;

	let fichiers: Document[] = [];
	/** Les décisions d'AG transcrites, lues après le règlement (29/10/2026). */
	let decisions: Document[] = [];
	let chargement = false;
	let erreur = '';
	/** L'état d'après lequel les fichiers ont été lus : relu par l'onglet — un
	 *  fichier joint, une transcription validée —, il les fait relire. */
	let etatLu: EtatReglement | null = null;

	let edition = false;
	let provenance = '';
	/** Les noms protégés, un par ligne, tels que saisis. */
	let nomsSaisis = '';
	let enregistrement = false;

	const lignes = (texte: string) =>
		texte
			.split('\n')
			.map((n) => n.trim())
			.filter(Boolean);
	$: nomsProteges = etat.noms_proteges ?? [];

	$: if ($isAdmin && etat.categorie_id !== null && etat !== etatLu) {
		etatLu = etat;
		lire(etat.categorie_id);
	}

	async function lire(categorieId: number) {
		//  L'attente ne se montre qu'à la première lecture : une relecture ne
		//  doit pas démonter le formulaire ouvert.
		chargement = !fichiers.length && !decisions.length;
		try {
			[fichiers, decisions] = await Promise.all([
				docsApi.list(categorieId),
				typeof etat.categorie_ag_id === 'number' ? docsApi.list(etat.categorie_ag_id) : [],
			]);
			erreur = '';
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	}

	/** L'onglet relit son état, et l'état relu fait relire les fichiers. */
	async function apresChangement() {
		await onRecharger();
	}

	function basculerEdition() {
		provenance = etat.provenance ?? '';
		nomsSaisis = nomsProteges.join('\n');
		edition = !edition;
	}

	async function enregistrer() {
		if (!provenance.trim()) {
			toast('error', $t('La provenance du texte est obligatoire.'));
			return;
		}
		enregistrement = true;
		try {
			const noms = lignes(nomsSaisis);
			etat = await reglementApi.modifierProvenance(provenance.trim());
			if (noms.join('\n') !== nomsProteges.join('\n')) {
				etat = await reglementApi.modifierNomsProteges(noms);
			}
			edition = false;
			toast('success', $t('Texte du règlement enregistré.'));
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enregistrement = false;
		}
	}
</script>

<section class="card config-section">
	<div class="entete">
		<h3 class="config-section-title">{$t('Texte du règlement')}</h3>
		{#if $isAdmin && etat.categorie_id !== null}
			<!--  Le mode se lit sur l'icône qui a ouvert le formulaire (`ux-patterns` §13 bis). -->
			<button
				class="btn-icon-edit"
				aria-label={edition ? $t('Annuler la modification') : $t('Modifier le texte du règlement')}
				title={edition ? $t('Annuler la modification') : $t('Modifier')}
				aria-pressed={edition}
				on:click={basculerEdition}
			>
				<IconeAction icone="pencil" />
			</button>
		{/if}
	</div>
	{#if $isAdmin && etat.categorie_id !== null}
		<EtatListe {chargement} {erreur}>
			{#if edition}
				<!--  `encadre={false}` : la section EST le cadre (#425). -->
				<FormulaireCreation titre={$t('Modifier le texte du règlement')} encadre={false}>
					<form on:submit|preventDefault={enregistrer}>
						<label class="field">
							<span>{$t('Provenance')} <EtoileRequis vide={!provenance.trim()} /></span>
							<input
								type="text"
								bind:value={provenance}
								maxlength="300"
								placeholder={$t('la numérisation du règlement et de ses modificatifs')}
							/>
							<span class="aide">
								{$t("Complète « d'après … » sous chaque réponse de l'assistant.")}
							</span>
						</label>
						<label class="field">
							<span>{$t('Noms protégés')}</span>
							<textarea bind:value={nomsSaisis} rows="4" placeholder={$t('Un nom par ligne')}
							></textarea>
							<span class="aide">
								{$t(
									"Une citation ne montre ces noms, ni le nom qui suit « Maître », qu'à l'administration : les autres lecteurs lisent « [nom masqué] ».",
								)}
							</span>
						</label>
						<div class="field">
							<span class="libelle-groupe" id="reglement-pieces">{$t('Pièces jointes')}</span>
							<div role="group" aria-labelledby="reglement-pieces">
								<DocumentsRattaches
									cible="categorie"
									objetId={etat.categorie_id}
									documents={fichiers}
									idChamp="reglement-fichiers"
									accept={ACCEPT_FICHIERS_REGLEMENT}
									types={typesFichiersReglement($t)}
									onAjoute={apresChangement}
									onSupprimer={(_, docId) =>
										supprimerDocument(docId, $t('ce fichier du règlement'), apresChangement)}
								/>
							</div>
						</div>
						<p class="aide">
							{$t(
								"L'assistant lit tous les fichiers Markdown joints, mis bout à bout dans l'ordre d'ajout. Un fichier part dès qu'on le choisit, et se retire d'une croix.",
							)}
						</p>
						{#if typeof etat.categorie_ag_id === 'number'}
							<div class="field">
								<span class="libelle-groupe" id="reglement-decisions">{$t("Décisions d'AG")}</span>
								<div role="group" aria-labelledby="reglement-decisions">
									<DocumentsRattaches
										cible="categorie"
										objetId={etat.categorie_ag_id}
										documents={decisions}
										idChamp="reglement-decisions-fichiers"
										accept={ACCEPT_FICHIERS_REGLEMENT}
										types={typesFichiersReglement($t)}
										onAjoute={apresChangement}
										onSupprimer={(_, docId) =>
											supprimerDocument(docId, $t("ces décisions d'AG"), apresChangement)}
									/>
								</div>
							</div>
							<p class="aide">
								{$t(
									"Les résolutions d'une AG, sans noms, un fichier Markdown par assemblée",
								)}{SEPARATEUR.tiret}{$t(
									"le plus souvent nés d'une transcription validée ci-dessous. L'assistant les lit après le règlement, de la plus ancienne à la plus récente.",
								)}
							</p>
						{/if}
						<PiedFormulaire enCours={enregistrement} on:annule={() => (edition = false)} />
					</form>
				</FormulaireCreation>
			{:else}
				<dl class="lecture">
					<dt>{$t('Provenance')}</dt>
					<dd>{etat.provenance ?? $t('Non renseignée — à saisir par le crayon.')}</dd>
					<dt>{$t('Noms protégés')}</dt>
					<dd>
						{#if nomsProteges.length}
							<ul class="noms">
								{#each nomsProteges as nom (nom)}<li>{nom}</li>{/each}
							</ul>
						{:else}{$t('Aucun')}{SEPARATEUR.tiret}{$t(
								'seul le nom qui suit « Maître » est masqué.',
							)}{/if}
					</dd>
					<dt>{$t("Fichiers lus par l'assistant")}</dt>
					<dd><ListeDocuments documents={fichiers} /></dd>
					<dt>{$t("Décisions d'AG lues par l'assistant")}</dt>
					<dd>
						{#if decisions.length}<ListeDocuments documents={decisions} />{:else}{$t(
								'Aucune',
							)}{SEPARATEUR.tiret}{$t("les PV transcrits et validés s'y ajoutent.")}{/if}
					</dd>
				</dl>
				<p class="aide">{$t("Section visible de l'administration seule.")}</p>
			{/if}
		</EtatListe>
	{:else if etat.lien_reglement}
		<p class="phrase">
			<PhraseBalisee
				phrase={$t('Le règlement de copropriété est disponible sur le site : {lien}.')}
				liens={{
					lien: { href: etat.lien_reglement, texte: $t('consulter le règlement de copropriété') },
				}}
			/>
		</p>
	{:else}
		<p class="phrase">
			{$t('Le règlement de copropriété est disponible sur le site, dans la Fiche.')}
		</p>
	{/if}
</section>

<style>
	.entete {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.phrase {
		margin: 0;
	}
	.lecture {
		margin: 0;
	}
	.lecture dt {
		font-size: var(--fs-xs);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-text-muted);
		margin-top: 0.6rem;
	}
	.lecture dt:first-child {
		margin-top: 0;
	}
	.lecture dd {
		margin: 0.2rem 0 0;
	}
	.noms {
		margin: 0;
		padding-left: 1.2rem;
	}
</style>
