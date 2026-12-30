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
  pour les lui redescendre en dix-sept props. Ceux d'UN bail vivent depuis le
  30/12/2026 dans `SectionPersonneBaux` (#4364), où la liste se plie. La raison donnée — « les modales
  de confirmation vivent dans l'écran » — est tombée avec elles : terminer se
  confirme EN PLACE dans la carte (`GesteEnPlace`), et supprimer passe par
  `confirmerPuis(SUPPRESSION(…))`.

  ⚠️ Restent à l'écran hôte la liste des baux, l'ouverture de la création et la
  correction et les accès d'un bail (`GestesBail`), qu'ouvre aussi la vue bailleur.
-->
<script lang="ts">
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import FormulaireBail from '#lib/components/FormulaireBail.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import SectionPersonneBaux from '#lib/components/SectionPersonneBaux.svelte';
	import BauxSupprimes from '#lib/components/BauxSupprimes.svelte';
	import LotsRendus from '#lib/components/LotsRendus.svelte';
	import LocatairesSuccessifs from '#lib/components/LocatairesSuccessifs.svelte';
	import Onglet from '#lib/components/Onglet.svelte';
	import { quandAuthResolue } from '#lib/stores/auth.ts';
	import { TITRE_ARCHIVES } from '#lib/archives.ts';
	import { accesDuBailleur, accesDuConseil, badgesDesBaux } from '#lib/acces-bail.ts';
	import { ouvertOuSeul } from '#lib/accordeon.ts';
	import { bailleur as bailApi, type Bail, type MonLot } from '#lib/api/index.ts';
	import {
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
	import { chercherPersonnes, lieuxDesLots } from '#lib/baux-en-liste.ts';
	import { confirmerPuis, SUPPRESSION } from '#lib/confirmation.ts';
	import { messageErreur, relireApresEcriture } from '#lib/erreurs.ts';
	import { toast } from '#lib/components/Toast.svelte';

	//  Les routes viennent de la TABLE, jamais écrites ici (`lint:pages`).
	//  Les sous-onglets de l'écran qui l'accueille : l'Espace CS ou Mes lots.
	$: ROUTE_BAUX_ACTIFS = conseil
		? routeSousOnglet('espace-cs', 'baux', 'actif')
		: routeSousOnglet('mon-lot', 'location', 'actif');
	$: ROUTE_BAUX_ARCHIVES = conseil
		? routeSousOnglet('espace-cs', 'baux', 'archives')
		: routeSousOnglet('mon-lot', 'location', 'archives');
	import { routeSousOnglet } from '#lib/routes-onglets.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { t, type Traduire } from '#lib/i18n/index.ts';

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
			//  Sa section s'ouvre : dans une liste repliée, rien d'autre ne dirait où il est.
			recherche = '';
			choisie = nouvellesBaux[0];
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

	//  Les badges de chaque bail en cours, en UNE lecture, relus dès que la liste change (#3955).
	$: routes = gestesBail(conseil);
	$: client = conseil ? accesDuConseil : accesDuBailleur;
	const badges = badgesDesBaux();
	function relireBadges(..._quand: unknown[]) {
		if (bauxActifs.length) void badges.relire(client);
	}
	$: if (!bauxLoading) relireBadges(baux);

	//  Un bloc par PERSONNE, ses lots dedans (`parPersonne`, la clé servie).
	$: grouped = parPersonne(bailTab === 'actif' ? bauxActifs : bauxTermines);
	$: lieux = lieuxDesLots([...lots, ...duConseil.lots]);
	let recherche = '';
	$: trouves = chercherPersonnes(grouped, lieux, recherche);

	//  La section ouverte (#4364), une à la fois. On retient le BAIL cliqué et non la clé de la
	//  personne : corriger son nom change cette clé, et la section qu'on corrige se refermerait.
	let choisie: Bail | null | undefined = undefined;
	//  « Replié à la main » vaut pour la liste qu'on regardait : une autre recherche, un autre
	//  onglet, et la personne seule à répondre s'ouvre de nouveau.
	function autreListe(..._quand: unknown[]) {
		if (choisie === null) choisie = undefined;
	}
	$: autreListe(bailTab, recherche);
	$: ouverte = ouvertOuSeul(
		trouves,
		choisie,
		(g, bail) => g.cle === bail.locataire_cle || g.baux.some((b) => b.id === bail.id),
	);

	const titreVide = (desBaux: boolean, onglet: string, t: Traduire) =>
		desBaux
			? t('Aucun bail ne correspond à cette recherche.')
			: onglet === 'actif'
				? t('Aucun bail actif.')
				: t('Aucun bail terminé.');

	//  Ceux du bailleur, ou TOUS ceux de la résidence pour le conseil (#3778).
	$: lotsCoches = conseil
		? lotsACocher(duConseil.lots, bauxActifs, true, $t, duConseil.nommes)
		: lotsACocher(lots, bauxActifs, false, $t);
</script>

<div class="colonne">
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

	<!--  Au conseil seul : un bailleur a quelques baux, le conseil a ceux de la résidence. -->
	{#if conseil}
		<ReglagesListe>
			<ChampRecherche
				id="baux-recherche"
				bind:valeur={recherche}
				placeholder={$t('Dupont, 214, parking 12…')}
				dans={$t('locataire, bailleur, lot, e-mail et téléphone')}
			/>
		</ReglagesListe>
	{/if}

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

	<EtatListe
		chargement={bauxLoading}
		erreur={bauxErreur}
		vide={trouves.length === 0}
		titreVide={titreVide(grouped.length > 0, bailTab, $t)}
	>
		{#each trouves as groupe (groupe.cle)}
			<SectionPersonneBaux
				{groupe}
				bind:baux
				{conseil}
				ouvert={ouverte?.cle === groupe.cle}
				surBascule={() => (choisie = ouverte?.cle === groupe.cle ? null : groupe.bail)}
				{lieux}
				{badges}
				{lireBaux}
				{ouvrirEditionLocataire}
				{ouvrirAccesBail}
				supprimer={(bail) => void supprimerBail(bail)}
			/>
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
</style>
