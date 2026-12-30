<!--
  Espace CS › Matériel & clés (#4362) — où est la clé du toit, qui a la tondeuse.

  Un registre qu'on tient par gestes d'un appui (« Je prends », « Je rends »), depuis la liste
  ou depuis le QR code de l'étiquette, qui ouvre la fiche (`#objet-<id>`). Le reste se tient
  seul : un rappel à qui tarde, une tournée par an.

  🔒 Conseil syndical et administration : où se range une clé et ce qu'elle ouvre ne sortent
  d'ici ni par un export, ni par un message.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { materiel as materielApi, type ObjetCommun } from '#lib/api/index.ts';
	import { basculer } from '#lib/accordeon.ts';
	import BoutonNouveau from '#lib/components/BoutonNouveau.svelte';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import IconeAttente from '#lib/components/IconeAttente.svelte';
	import ListeEtArchives from '#lib/components/ListeEtArchives.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { archiverPuis, confirmerPuis, SUPPRESSION } from '#lib/confirmation.ts';
	import { cibleDuHash, revelerCible } from '#lib/deepLink.ts';
	import { MATERIEL } from '#lib/entites/materiel.ts';
	import { messageErreur, relireApresEcriture, tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import {
		NATURES_OBJET,
		SUIVIS_OBJET,
		corpsDeCreation,
		corpsDeLObjet,
		filtrerObjets,
		objetIncomplet,
		rangementsConnus,
		saisieDeLObjet,
		saisieViergeObjet,
	} from '#lib/materiel.ts';
	import { gestesObjet } from '#lib/materiel-gestes.ts';
	import { ouverturePdf } from '#lib/ouverture-pdf.ts';
	import { remplacerParId } from '#lib/utils.ts';
	import CarteObjet from './CarteObjet.svelte';
	import ChampsObjet from './ChampsObjet.svelte';

	/** Courants et archivés ensemble : une fiche visée par un QR code se cherche dans les deux. */
	let objets: ObjetCommun[] = [];
	let chargement = true;
	let erreur = '';

	let recherche = '';
	let nature = '';
	let suivi = '';
	let ouvert: number | null = null;

	let creationOuverte = false;
	let nouveau = saisieViergeObjet();
	let editId: number | null = null;
	let form = saisieViergeObjet();
	let enregistrement = false;
	let envoiPhoto = false;

	const pdf = ouverturePdf();

	async function relire() {
		const [actifs, archives] = await Promise.all([materielApi.list(), materielApi.archives()]);
		objets = [...actifs, ...archives];
	}

	const remplacer = (maj: ObjetCommun) => (objets = remplacerParId(objets, maj));
	const gestes = gestesObjet(remplacer, relire);

	onMount(async () => {
		try {
			await relire();
		} catch (e) {
			erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			chargement = false;
		}
	});

	//  Le QR code d'une étiquette, ou le lien d'un rappel — y compris quand l'onglet est déjà
	//  ouvert : seule l'adresse change alors, rien ne se remonte.
	$: if (!chargement && !erreur && $lieu.url.hash) viser();

	function viser() {
		const id = cibleDuHash('objet');
		if (id === null) return;
		const vise = objets.find((o) => o.id === id);
		if (!vise) {
			toast('error', $t('Cette fiche n’existe plus.'));
			return;
		}
		if (vise.archivee) {
			toast('info', $t('{repere} est aux Archives, en bas de la liste.', { repere: vise.repere }));
			return;
		}
		recherche = nature = suivi = '';
		ouvert = id;
		revelerCible(`objet-${id}`);
	}

	$: liste = filtrerObjets(objets, { nature, suivi, recherche });
	$: affiches = liste.filter((o) => !o.archivee);
	$: rangements = rangementsConnus(objets);
	$: filtre = !!(recherche || nature || suivi);
	$: etiquettes = materielApi.urlEtiquettes({ nature });

	function ouvrirCreation() {
		//  On vide un tiroir : la suivante est du même type, au même endroit.
		nouveau = saisieViergeObjet(nouveau.nature, nouveau.rangement);
		editId = null;
		creationOuverte = true;
	}

	async function creer() {
		if (objetIncomplet(nouveau)) return;
		enregistrement = true;
		await tenter(async () => {
			const cree = await materielApi.create(corpsDeCreation(nouveau));
			objets = [...objets, cree];
			creationOuverte = false;
			recherche = nature = suivi = '';
			//  La fiche s'OUVRE : son repère vient d'être posé, il reste à l'étiqueter.
			ouvert = cree.id;
			revelerCible(`objet-${cree.id}`);
		}, $t('Fiche ajoutée'));
		enregistrement = false;
	}

	function modifier(o: ObjetCommun) {
		creationOuverte = false;
		form = saisieDeLObjet(o);
		editId = o.id;
	}

	async function enregistrer() {
		if (editId === null || objetIncomplet(form)) return;
		enregistrement = true;
		const id = editId;
		await tenter(async () => {
			remplacer(await materielApi.update(id, corpsDeLObjet(form)));
			editId = null;
		}, $t('Fiche enregistrée'));
		enregistrement = false;
	}

	const archiver = (o: ObjetCommun, archivee: boolean) =>
		archiverPuis(o.repere, $t('les Archives'), archivee, async () => {
			await materielApi.archiver(o.id, archivee);
			await relireApresEcriture(relire);
		});

	const supprimer = (o: ObjetCommun) =>
		confirmerPuis(
			SUPPRESSION(
				$t('{repere}, son historique et ses photos', { repere: `${o.repere} « ${o.libelle} »` }),
			),
			$t('Fiche supprimée'),
			async () => {
				await materielApi.remove(o.id);
				await relireApresEcriture(relire);
			},
		);
</script>

<div class="actions-onglet">
	<BoutonNouveau
		ouvert={creationOuverte}
		libelle={$t(MATERIEL.libelleNouveau)}
		on:basculer={ouvrirCreation}
	/>
	{#if objets.some((o) => !o.archivee)}
		<a
			class="btn btn-outline"
			href={etiquettes}
			aria-busy={$pdf.has(etiquettes)}
			on:click={(e) => pdf.suivre(e, etiquettes)}
		>
			<IconeAttente enCours={$pdf.has(etiquettes)}><span aria-hidden="true">🏷️</span></IconeAttente>
			{nature === 'cle'
				? $t('Étiquettes des clés (PDF)')
				: nature === 'materiel'
					? $t('Étiquettes du matériel (PDF)')
					: $t('Toutes les étiquettes (PDF)')}
		</a>
	{/if}
</div>

<ReglagesListe>
	<ChampRecherche
		id="recherche-materiel"
		bind:valeur={recherche}
		placeholder={$t('C-04, toit, tondeuse…')}
		dans={$t('le repère, le nom, le rangement et qui l’a')}
	/>
	<ChoixPastilles
		options={NATURES_OBJET.map((n) => ({ val: n.val, label: $t(n.pluriel) }))}
		bind:valeur={nature}
		compte={affiches.length}
		libelle={$t('Type')}
		libelleDevant
	/>
	<ChoixPastilles
		options={SUIVIS_OBJET.map((s) => ({ val: s.val, label: $t(s.label) }))}
		bind:valeur={suivi}
		compte={affiches.length}
		libelle={$t('Suivi')}
		libelleDevant
	/>
</ReglagesListe>

{#if creationOuverte}
	<FormulaireCreation titre={$t(MATERIEL.libelleNouveau)}>
		<form on:submit|preventDefault={creer}>
			<ChampsObjet bind:saisie={nouveau} bind:envoi={envoiPhoto} {rangements} />
			<PiedFormulaire
				enCours={enregistrement}
				desactive={objetIncomplet(nouveau) || envoiPhoto}
				on:annule={() => (creationOuverte = false)}
			/>
		</form>
	</FormulaireCreation>
{/if}

{#if chargement || erreur || liste.length === 0}
	<EtatListe
		{chargement}
		{erreur}
		vide={liste.length === 0}
		titreErreur={$t('Impossible d’afficher les clés et le matériel')}
		titreVide={filtre ? $t('Rien ne correspond') : $t('Aucune clé, aucun matériel')}
		messageVide={filtre
			? ''
			: $t('Un nom et un rangement suffisent pour commencer ; les étiquettes s’impriment après.')}
	/>
{:else}
	<ListeEtArchives
		{liste}
		titreVideCourant={filtre ? $t('Rien ne correspond hors des Archives') : $t('Tout est archivé')}
		let:items
	>
		{#each items as o (o.id)}
			<CarteObjet
				objet={o}
				{gestes}
				expanded={ouvert === o.id}
				enEdition={editId === o.id}
				bind:saisie={form}
				{enregistrement}
				{rangements}
				onBasculer={() => (ouvert = basculer(ouvert, o.id))}
				onModifier={() => modifier(o)}
				onAnnuler={() => (editId = null)}
				onEnregistrer={enregistrer}
				onArchiver={(archivee) => archiver(o, archivee)}
				onSupprimer={() => supprimer(o)}
				onPhotos={remplacer}
			/>
		{/each}
	</ListeEtArchives>
{/if}
