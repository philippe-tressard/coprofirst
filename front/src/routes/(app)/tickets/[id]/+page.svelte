<script lang="ts">
	//  ── Le lien d'une affaire montre SA CARTE, dépliée (15/10/2026) ──────────
	//  Cette page est atteinte par un lien : courriel, groupe, « Copier le lien ».
	//  Elle rendait une FICHE à part — en-tête, boutons « Changer le statut »,
	//  Historique —, et la même affaire se lisait autrement qu'au fil d'activité
	//  et dans la liste (signalé à l'écran). Elle rend désormais la carte de la
	//  liste, seule et dépliée : même corps, mêmes gestes, par la même porte
	//  (`#lib/affaires-en-liste`). Le changement d'état passe par la Suite, comme
	//  partout ailleurs ; la corbeille, par les Archives (`ux-patterns` §8).
	//
	//  Ce qui lui reste PROPRE : le fil de MESSAGES, que la carte ne porte pas —
	//  les notifications de réponse pointent un message (`#msg-42`).
	import { onMount, tick } from 'svelte';
	import { writable } from 'svelte/store';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { isAdmin } from '#lib/stores/auth.ts';
	import {
		tickets as ticketsApi,
		messagesTicket,
		reclassement as reclassementApi,
		ApiError,
		type PropositionReclassement as PropositionReclassementServie,
		type Ticket,
		type TicketMessage,
	} from '#lib/api/index.ts';
	import { affairesEnListe } from '#lib/affaires-en-liste.ts';
	import { estArchive } from '#lib/recherche-affaires.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { estAbsent, messageErreur } from '#lib/erreurs.ts';
	import ListeTickets from '#lib/components/ListeTickets.svelte';
	import FilMessagesTicket from '#lib/components/FilMessagesTicket.svelte';
	import FilAriane from '#lib/components/FilAriane.svelte';
	import PropositionReclassement from '#lib/components/PropositionReclassement.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { TICKET } from '#lib/entites/ticket.ts';
	import { HREF_VERS_PAGE } from '#lib/pages.ts';
	import { siteNomStore } from '#lib/stores/pageConfig.ts';
	import { estActualite, PARAMETRE_REPONDRE } from '#lib/tickets.ts';
	import { aboutirGeste, ouvrirGeste } from '#lib/aboutissement.ts';
	import { t } from '#lib/i18n/index.ts';

	$: _siteNom = $siteNomStore;
	$: ticketId = Number($lieu.params.id);

	//  Une liste d'UNE affaire : c'est ce qui donne à cette page la carte de la
	//  liste, sans en écrire une seconde. Une suppression la vide — on rejoint
	//  alors la liste, la page n'a plus d'objet.
	const liste = writable<Ticket[]>([]);
	const affaires = affairesEnListe(liste, {
		apresSuppression: () => goto('/tickets'),
	});
	const { etat, gestes } = affaires;
	$: ticket = $liste[0] ?? null;

	let messages: TicketMessage[] = [];
	//  Un dossier Bug dont l'éditeur propose la catégorie (#3733) : servie à l'auteur seul.
	let proposition: PropositionReclassementServie | null = null;
	let loading = true;
	/**  Non vide = on n'a PAS pu lire l'affaire. Distinct de « elle n'existe pas ». */
	let erreur = '';
	let sending = false;
	//  Lié à `EvolForm` : le formulaire de réponse le propose en section
	//  Diffusion, la page décide de ce qu'il masque.
	let newInterne = false;

	// ── Lire d'abord, écrire ensuite ───────────────────────────────────────
	// On vient ici pour LIRE : le bloc de réponse est replié derrière un bouton,
	// ouvert par son bouton, sous le fil (`FilMessagesTicket`).
	let repondreOuvert = false;
	$: if (repondreOuvert) ouvrirGeste('affaire.repondre'); //  Le geste mesuré (#1633).
	let msgVise: number | null = null;

	//  Le lien « Répondre » d'une réponse de la Suite (n° 90) mène ici, formulaire
	//  ouvert ; le paramètre se retire, pour qu'un second clic le rouvre.
	$: if (ticket && $lieu.url.searchParams.has(PARAMETRE_REPONDRE)) ouvrirDepuisLaSuite();
	function ouvrirDepuisLaSuite() {
		repondreOuvert = true;
		const url = new URL(window.location.href);
		url.searchParams.delete(PARAMETRE_REPONDRE);
		queueMicrotask(() => goto(url, { state: page.state, shallow: true, replace: true }));
	}

	onMount(async () => {
		// Ancre `#msg-42` : les notifications de réponse pointent sur le message
		// qui a déclenché l'alerte — on y descend, plutôt qu'en haut d'un fil long.
		const ancre = window.location.hash.match(/^#msg-(\d+)$/);
		if (ancre) msgVise = Number(ancre[1]);
		try {
			const [lu, lus] = await Promise.all([
				ticketsApi.get(ticketId),
				ticketsApi.messages(ticketId),
			]);
			liste.set([lu]);
			messages = lus;
			//  Une lecture de plus, pour un dossier Bug seulement ; muette si elle échoue.
			if (lu.categorie === 'bug')
				proposition = await reclassementApi.get(ticketId).catch(() => null);
			await affaires.deplier(lu);
			if (msgVise !== null) {
				await tick();
				document.getElementById(`msg-${msgVise}`)?.scrollIntoView({ block: 'center' });
			}
		} catch (err) {
			//  🔴 « Introuvable » et « illisible » ne sont PAS la même chose (#816) :
			//  seul un 404 constate une absence.
			if (estAbsent(err)) toast('error', $t('{objet} introuvable', { objet: $t(TICKET.libelle) }));
			else if (err instanceof ApiError) erreur = err.message;
			else erreur = $t('Dossier illisible pour le moment — réessayez dans un instant.');
		} finally {
			loading = false;
		}
	});

	//  UNE seule forme d'évolution sur cet écran (#431) : la réponse enregistre un
	//  `TicketMessage`, qui alimente le fil de bulles ; le fil de la carte se relit.
	async function sendMessage(e: CustomEvent) {
		const data = e.detail;
		if (!data.contenu?.trim()) return;
		sending = true;
		try {
			const msg = await ticketsApi.addMessage(ticketId, {
				contenu: data.contenu,
				interne: !!data.interne,
				fichiers_urls: data.fichiers_urls ?? [],
				assiste_ia: data.assiste_ia,
				email_externe: data.email_externe,
			});
			aboutirGeste('affaire.repondre');
			messages = [...messages, msg];
			newInterne = false;
			repondreOuvert = false;
			await affaires.chargerFil(ticketId);
		} catch (err) {
			toast('error', messageErreur(err));
		} finally {
			sending = false;
		}
	}

	//  Corriger ou retirer SON message, tant que l'affaire est ouverte (#2722) : la
	//  route refuse le reste ; le fil de la carte se relit, comme à l'envoi.
	async function corrigerMessage(id: number, contenu: string): Promise<boolean> {
		try {
			const maj = await messagesTicket.modifierMessage(ticketId, id, { contenu });
			messages = messages.map((m) => (m.id === id ? maj : m));
			await affaires.chargerFil(ticketId);
			return true;
		} catch (err) {
			toast('error', messageErreur(err));
			return false;
		}
	}
	//  La décision rend le dossier : reclassé, il change de catégorie ; gardé privé, il
	//  est clos. Le fil de la carte se relit, comme après une réponse.
	async function apresReclassement(maj: Ticket) {
		proposition = null;
		liste.set([maj]);
		await affaires.chargerFil(ticketId);
	}

	async function retirerMessage(id: number) {
		try {
			await messagesTicket.supprimerMessage(ticketId, id);
			messages = messages.filter((m) => m.id !== id);
			await affaires.chargerFil(ticketId);
		} catch (err) {
			toast('error', messageErreur(err));
		}
	}
</script>

<svelte:head><title>{$t(TICKET.libelle)} #{ticketId} — {_siteNom}</title></svelte:head>

<FilAriane
	segments={[
		{ libelle: $t(HREF_VERS_PAGE['/tickets']?.navLabel ?? TICKET.libelle), href: '/tickets' },
	]}
	courant={ticket?.titre ?? $t(TICKET.libelle)}
/>

{#if loading}
	<EtatListe chargement />
{:else if erreur}
	<!--  L'échec AVANT le vide : dire « introuvable » quand on n'a pas pu
	      regarder, c'est affirmer une absence qu'on n'a pas constatée. -->
	<div class="empty-state">
		<h3>{$t('Impossible d’afficher ce dossier')}</h3>
		<p>{erreur}</p>
	</div>
{:else if !ticket}
	<div class="empty-state">
		<h3>{$t('{objet} introuvable', { objet: $t(TICKET.libelle) })}</h3>
	</div>
{:else}
	<!--  Le titre de la page, pour qui navigue par les titres : la carte porte le
	      sien en bouton (il plie la carte), qui n'est pas un intitulé. -->
	<h1 class="sr-only">{ticket.titre}</h1>
	<div class="colonne-lecture affaire-seule">
		<ListeTickets
			tickets={$liste}
			archive={estArchive(ticket)}
			{...$etat}
			peutAdministrer={$isAdmin}
			{gestes}
		/>
	</div>

	{#if proposition}
		<div class="colonne-lecture">
			<PropositionReclassement {ticketId} {proposition} decide={apresReclassement} />
		</div>
	{/if}

	<!--  LE FIL DES MESSAGES — à ne pas confondre avec le fil de la carte, au-dessus :
	      deux tables, deux fils. Pas de messages sur une actualité : elle informe,
	      on n'y répond pas au conseil comme dans un dossier. -->
	{#if !estActualite(ticket)}
		<FilMessagesTicket
			{ticket}
			{messages}
			evolutions={$etat.evolsMap[ticket.id] ?? []}
			{msgVise}
			{sending}
			bind:repondreOuvert
			bind:newInterne
			on:envoyer={(e) => sendMessage(e)}
			corriger={corrigerMessage}
			retirer={retirerMessage}
		/>
	{/if}
{/if}

<style>
	/*  La colonne de lecture : la même largeur pour la carte et le fil des
	    messages — `.colonne-lecture` (`normes.css`), posée sur chaque bloc. */
	.affaire-seule {
		margin-bottom: 1rem;
	}
</style>
