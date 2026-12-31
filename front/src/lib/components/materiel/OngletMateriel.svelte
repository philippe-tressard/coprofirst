<!--
  Espace CS › Matériel & clés (#4362) — où est la clé du toit, qui a la tondeuse, ce qu'il reste
  d'ampoules.

  Un registre qu'on tient par gestes d'un appui (« Je prends », « Je rends »), depuis la liste
  ou depuis le QR code de l'étiquette, qui ouvre la fiche (`#objet-<id>`). Le reste se tient
  seul : un rappel à qui tarde, une tournée par an.

  La liste se range en un bandeau par type (#4415), tous pliés à l'arrivée ; un seul s'ouvre à
  la fois, les Archives comprises (arbitrage n° 17).

  🔒 Conseil syndical et administration : où se range une clé et ce qu'elle ouvre ne sortent
  d'ici ni par un export, ni par un message.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { materiel as materielApi, type NatureObjet, type ObjetCommun } from '#lib/api/index.ts';
	import { basculer, ouvertOuSeul, rouvertParUneAutreListe } from '#lib/accordeon.ts';
	import BoutonNouveau from '#lib/components/BoutonNouveau.svelte';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import IconeAttente from '#lib/components/IconeAttente.svelte';
	import ListeEtArchives from '#lib/components/ListeEtArchives.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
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
		corpsDeCorrection,
		corpsDeCreation,
		filtrerObjets,
		objetIncomplet,
		parNature,
		rangementsConnus,
		saisieDeLObjet,
		saisieViergeObjet,
	} from '#lib/materiel.ts';
	import { gestesObjet } from '#lib/materiel-gestes.ts';
	import { ouverturePdf } from '#lib/ouverture-pdf.ts';
	import { remplacerParId } from '#lib/utils.ts';
	import CarteObjet from './CarteObjet.svelte';
	import FormulaireObjet from './FormulaireObjet.svelte';

	/** Courants et archivés ensemble : une fiche visée par un QR code se cherche dans les deux. */
	let objets: ObjetCommun[] = [];
	let chargement = true;
	let erreur = '';

	let recherche = '';
	let nature = '';
	let suivi = '';
	let ouvert: number | null = null;
	/** Le bandeau choisi. `undefined` : personne n'a cliqué ; `null` : replié à la main. */
	let bandeau: NatureObjet | 'archives' | null | undefined = undefined;

	let creationOuverte = false;
	let nouveau = saisieViergeObjet();
	let editId: number | null = null;
	let form = saisieViergeObjet();
	/** La quantité à l'ouverture de la correction : inchangée, elle ne repart pas. */
	let quantiteLue: number | null = null;
	let enregistrement = false;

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
		montrer(vise);
	}

	/** Déplie la fiche ET son bandeau : pliée dedans, elle resterait hors de vue. */
	function montrer(o: ObjetCommun) {
		bandeau = o.nature;
		ouvert = o.id;
		revelerCible(`objet-${o.id}`);
	}

	const autreListe = rouvertParUneAutreListe(
		() => bandeau,
		(choix) => (bandeau = choix),
	);
	$: autreListe(nature, suivi, recherche);

	$: liste = filtrerObjets(objets, { nature, suivi, recherche });
	$: affiches = liste.filter((o) => !o.archivee);
	$: sections = parNature(affiches);
	$: archivesOuvertes = bandeau === 'archives' && liste.some((o) => o.archivee);
	$: ouverte = archivesOuvertes ? null : ouvertOuSeul(sections, bandeau, (s, n) => s.nature === n);
	$: rangements = rangementsConnus(objets);
	$: filtre = !!(recherche || nature || suivi);
	$: etiquettes = materielApi.urlEtiquettes({ nature });
	$: typeRetenu = NATURES_OBJET.find((n) => n.val === nature);

	const plier = (lequel: NatureObjet | 'archives') =>
		(bandeau = basculer(archivesOuvertes ? 'archives' : (ouverte?.nature ?? null), lequel));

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
			montrer(cree);
		}, $t('Fiche ajoutée'));
		enregistrement = false;
	}

	function modifier(o: ObjetCommun) {
		creationOuverte = false;
		form = saisieDeLObjet(o);
		quantiteLue = o.quantite;
		editId = o.id;
	}

	async function enregistrer() {
		if (editId === null || objetIncomplet(form)) return;
		enregistrement = true;
		const id = editId;
		await tenter(async () => {
			remplacer(await materielApi.update(id, corpsDeCorrection(form, quantiteLue)));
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
			{typeRetenu ? $t(typeRetenu.etiquettes) : $t('Toutes les étiquettes (PDF)')}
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
		<FormulaireObjet
			bind:saisie={nouveau}
			{rangements}
			{enregistrement}
			onEnregistrer={creer}
			onAnnuler={() => (creationOuverte = false)}
		/>
	</FormulaireCreation>
{/if}

{#snippet carte(o: ObjetCommun)}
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
{/snippet}

<EtatListe
	{chargement}
	{erreur}
	vide={liste.length === 0}
	titreErreur={$t('Impossible d’afficher les clés et le matériel')}
	titreVide={filtre ? $t('Rien ne correspond') : $t('Aucune clé, aucun matériel')}
	messageVide={filtre
		? ''
		: $t('Un nom et un rangement suffisent pour commencer ; les étiquettes s’impriment après.')}
>
	<ListeEtArchives
		{liste}
		titreVideCourant={filtre ? $t('Rien ne correspond hors des Archives') : $t('Tout est archivé')}
		{archivesOuvertes}
		surBasculeArchives={() => plier('archives')}
		let:items
		let:archives
	>
		{#if archives}
			{#each items as o (o.id)}{@render carte(o)}{/each}
		{:else}
			<!--  `garder` : une saisie commencée dans une fiche survit au repli de son bandeau. -->
			{#each sections as s (s.nature)}
				<SectionRepliee
					titre={$t(s.titre)}
					compte={s.objets.length}
					ouvert={ouverte?.nature === s.nature}
					surBascule={() => plier(s.nature)}
					enSerie
					garder
				>
					{#each s.objets as o (o.id)}{@render carte(o)}{/each}
				</SectionRepliee>
			{/each}
		{/if}
	</ListeEtArchives>
</EtatListe>
