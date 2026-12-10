<!--
  MenuPartage.svelte — « Partager » une affaire : copier son lien, l'envoyer par
  courriel, l'ajouter à son agenda (#3164).

  ## Pourquoi (28/11/2026)

  Demandé : *« offrir la possibilité d'une affaire de type évènement (avec date) de
  l'ajouter à son agenda — par défaut celui de sa plateforme, mais les autres aussi »*.
  Dix maquettes ; retenue : **H**, un menu « Partager » qui REMPLACE 🔗 sur la carte
  d'affaire — toutes les affaires, datées ou non, et l'actualité, qui en est une et
  partage sa liste. La rangée d'actions ne s'allonge pas ;
  en contrepartie, copier le lien coûte deux clics au lieu d'un. Arbitrage n° 5 révisé
  (`ARBITRAGES.md`), motif #1357 adapté : l'envoi par courriel est une entrée du menu.

  ## Ce qu'il ne décide pas

  - **Ce qui part** dans l'agenda : le serveur (`utils/rendez_vous`) — titre, dates,
    lieu, description (rien d'une affaire réservée au conseil), lien.
  - **Si l'agenda est proposé** : `agenda_propose`, servi avec l'affaire — datée, ni
    close ni annulée, pas finie. L'écran le LIT (`check-regles-partagees`).
  - **Quel agenda par défaut** : `#lib/agendas`, d'après l'appareil.

  ## La forme

  Une bulle née de l'icône au bureau (`#lib/bulle-ancree`, comme la suite du 🔗) ; une
  feuille montée du bas sous 480 px, sur un voile, avec sa poignée — la maquette H au
  téléphone. Échap ou un clic au dehors la ferment, et le focus revient à l'icône.
-->
<script lang="ts">
	import { tick } from 'svelte';
	import { agenda as agendaApi, type AgendaAffaire } from '#lib/api/index.ts';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import PartageCourriel from '#lib/components/PartageCourriel.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import {
		adresseAgenda,
		agendaParDefaut,
		attributsLien,
		autresAgendas,
		type Agenda,
	} from '#lib/agendas.ts';
	import { retournee, sousLIcone, type PositionBulle } from '#lib/bulle-ancree.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { portail } from '#lib/portail.ts';
	import { adresseAbsolue, copierTexte } from '#lib/presse-papiers.ts';
	import { lienTicket } from '#lib/tickets.ts';
	import { t } from '#lib/i18n/index.ts';

	/** L'affaire partagée. */
	export let id: number;
	/**  Ce qu'elle est pour le lecteur — une actualité EST une affaire (#1091), et la
	 *  page Affaires les montre ensemble : même menu, son nom à l'écran. */
	export let nom: 'affaire' | 'actualité' = 'affaire';
	/** « Ajouter à mon agenda » — SERVI (`agenda_propose`), jamais recalculé ici. */
	export let agendaPropose = false;

	let bouton: HTMLButtonElement;
	let zone: HTMLDivElement;
	let position: PositionBulle | null = null;
	let copie = false;
	let courriel = false;
	let autres = false;
	let agenda: AgendaAffaire | null = null;
	let erreurAgenda = '';
	let defaut: Agenda | null = null;

	//  Même adresse que `lien_ticket()` côté API : la PAGE de l'affaire.
	$: chemin = lienTicket(id);
	$: ics = agendaApi.icsUrl(id);
	$: liste = defaut ? autresAgendas(defaut) : [];
	//  Une phrase par nom : l'élision et le genre ne se composent pas (« l’affaire »).
	$: partagerLe = nom === 'actualité' ? $t('Partager l’actualité') : $t('Partager l’affaire');
	$: partagerCette =
		nom === 'actualité' ? $t('Partager cette actualité') : $t('Partager cette affaire');

	async function ouvrir() {
		defaut ??= agendaParDefaut({
			userAgent: navigator.userAgent,
			maxTouchPoints: navigator.maxTouchPoints,
		});
		await placer();
		zone?.querySelector<HTMLElement>('.ligne')?.focus();
		if (agendaPropose && !agenda) chargerAgenda();
	}
	/** Sous l'icône, ou au-dessus si la bulle sortirait par le bas — à chaque fois
	 *  qu'elle change de hauteur (« Autre agenda… » la déplie). */
	async function placer() {
		position = sousLIcone(bouton);
		await tick();
		//  La hauteur NATURELLE (`scrollHeight`) : bornée par `max-height`, la boîte
		//  tiendrait toujours sous l'icône — coupée, au lieu de se retourner.
		if (position && zone) position = retournee(position, bouton, zone.scrollHeight + 2);
	}
	async function basculerAutres() {
		autres = !autres;
		await placer();
	}
	async function chargerAgenda() {
		erreurAgenda = '';
		try {
			agenda = await agendaApi.get(id);
		} catch (e) {
			erreurAgenda = messageErreur(e, $t('Les agendas en ligne ne sont pas disponibles.'));
		}
	}
	function fermer(rendreLeFocus = false) {
		position = null;
		copie = courriel = autres = false;
		if (rendreLeFocus) bouton?.focus();
	}
	function basculer() {
		if (position) fermer();
		else ouvrir();
	}
	/*  `composedPath()` : le champ courriel REMPLACE son bouton au clic, qui a quitté le
	    DOM quand l'événement atteint la fenêtre (même piège que `BoutonLien`). */
	function clicDehors(e: MouseEvent) {
		const chemin = e.composedPath();
		if (position && !chemin.includes(zone) && !chemin.includes(bouton)) fermer();
	}
	function clavier(e: KeyboardEvent) {
		if (e.key === 'Escape') fermer(true);
	}
	async function copier() {
		copie = await copierTexte(adresseAbsolue(chemin));
		if (!copie) toast('error', $t('Copie impossible'));
	}
	/** Le lien part ou se télécharge : le menu a fini son office. */
	function apresAgenda() {
		setTimeout(() => fermer(), 0);
	}
</script>

<svelte:window on:click={clicDehors} on:resize={() => fermer()} />

<button
	bind:this={bouton}
	class="btn-icon"
	type="button"
	title={$t('Partager')}
	aria-label={partagerLe}
	aria-haspopup="dialog"
	aria-expanded={position !== null}
	on:click|stopPropagation={basculer}
>
	<IconeAction icone="share" />
</button>

{#if position && defaut}
	<div class="voile" use:portail role="presentation"></div>
	<div
		bind:this={zone}
		use:portail
		class="menu-partage"
		class:menu-dessus={position.dessus}
		role="dialog"
		tabindex="-1"
		aria-label={partagerCette}
		style:--haut="{position.haut}px"
		style:--droite="{position.droite}px"
		on:keydown={clavier}
	>
		<span class="poignee" aria-hidden="true"></span>
		<p class="titre-menu">{partagerCette}</p>
		<button type="button" class="ligne" on:click={copier}>
			<IconeAction icone="link" />
			{#if copie}<span class="fait" role="status">✓ {$t('Lien copié')}</span>{:else}{$t(
					'Copier le lien',
				)}{/if}
		</button>
		{#if courriel}
			<div class="courriel">
				<PartageCourriel
					cible={{ objet: 'ticket', id }}
					direct
					retour={bouton}
					on:fermer={() => fermer(true)}
				/>
			</div>
		{:else}
			<button type="button" class="ligne" on:click={() => (courriel = true)}>
				<IconeAction icone="mail" />{$t('Envoyer par courriel')}
			</button>
		{/if}
		{#if agendaPropose}
			<hr class="separation" />
			{@const href = adresseAgenda(defaut.cle, ics, agenda)}
			{#if href}
				<a class="ligne principale" {href} {...attributsLien(defaut.cle)} on:click={apresAgenda}>
					<IconeAction icone="calendar-plus" />
					<span class="libelle">{$t('Ajouter à {agenda}', { agenda: $t(defaut.libelle) })}</span>
					{#if defaut.sous}<span class="sous">{$t(defaut.sous)}</span>{/if}
				</a>
			{:else}
				<p class="ligne attente" aria-busy={!erreurAgenda}>
					<IconeAction icone="calendar-plus" />{erreurAgenda || $t('Préparation du rendez-vous…')}
				</p>
			{/if}
			<button type="button" class="ligne" aria-expanded={autres} on:click={basculerAutres}>
				<IconeAction icone={autres ? 'chevron-down' : 'chevron-right'} />{$t('Autre agenda…')}
			</button>
			{#if autres}
				<ul class="autres">
					{#each liste as a (a.cle)}
						{@const lien = adresseAgenda(a.cle, ics, agenda)}
						<li>
							{#if lien}
								<a
									class="ligne retrait"
									href={lien}
									{...attributsLien(a.cle)}
									on:click={apresAgenda}
								>
									<span class="libelle">{$t(a.libelle)}</span>
									{#if a.sous}<span class="sous">{$t(a.sous)}</span>{/if}
								</a>
							{:else}
								<span class="ligne retrait attente">{$t(a.libelle)}</span>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
		{/if}
	</div>
{/if}

<style>
	/*  Bureau : la bulle naît de l'icône — origine en haut à droite, 200 ms, de 96 % à
	    100 %, jamais de zéro (`emil-design-eng`, comme la suite du 🔗). */
	.menu-partage {
		position: fixed;
		z-index: 60;
		top: var(--haut);
		right: var(--droite);
		width: min(300px, calc(100vw - 16px));
		max-height: calc(100vh - var(--haut) - 8px);
		overflow-y: auto;
		padding: 0.35rem;
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		box-shadow: var(--shadow);
		font-size: var(--fs-base);
		transform-origin: 100% 0;
		animation: menu-entree var(--duree-apparition) var(--ease-out);
	}
	.menu-partage.menu-dessus {
		max-height: calc(100vh - 16px);
		transform-origin: 100% 100%;
	}
	.voile,
	.poignee,
	.titre-menu {
		display: none;
	}
	.ligne {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		width: 100%;
		min-height: 40px;
		margin: 0;
		padding: 0 0.6rem;
		border: 0;
		border-radius: var(--radius);
		background: transparent;
		color: var(--color-text);
		font: inherit;
		text-align: left;
		text-decoration: none;
		cursor: pointer;
	}
	.ligne:focus-visible {
		outline: 2px solid var(--color-primary);
		outline-offset: -2px;
	}
	@media (hover: hover) and (pointer: fine) {
		.ligne:hover {
			background: var(--color-bg);
		}
	}
	.principale {
		color: var(--color-primary);
		font-weight: 600;
	}
	.libelle {
		flex: 1;
		min-width: 0;
	}
	.sous {
		color: var(--color-text-muted);
		font-size: var(--fs-sm);
		font-weight: 400;
	}
	.retrait {
		padding-left: 2.35rem;
	}
	.attente {
		color: var(--color-text-muted);
		cursor: default;
	}
	.fait {
		color: var(--color-success);
		font-weight: 600;
	}
	.courriel {
		padding: 0 0.4rem 0.4rem;
	}
	.separation {
		margin: 0.3rem 0.4rem;
		border: 0;
		border-top: 1px solid var(--color-border);
	}
	.autres {
		margin: 0;
		padding: 0;
		list-style: none;
	}
	@keyframes menu-entree {
		from {
			opacity: 0;
			transform: scale(0.96) translateY(-4px);
		}
	}

	/*  Téléphone : une feuille qui monte du bas, sur un voile (maquette H). */
	@media (max-width: 480px) {
		.voile {
			display: block;
			position: fixed;
			inset: 0;
			z-index: 59;
			background: var(--color-voile-modale);
		}
		.menu-partage {
			top: auto;
			right: 0;
			bottom: 0;
			left: 0;
			width: auto;
			max-height: 85vh;
			padding: 0.5rem 0.75rem calc(0.75rem + env(safe-area-inset-bottom));
			border-radius: calc(var(--radius) * 2) calc(var(--radius) * 2) 0 0;
			transform-origin: 50% 100%;
			animation-name: feuille-entree;
		}
		.poignee {
			display: block;
			width: 40px;
			height: 5px;
			margin: 0 auto 0.5rem;
			border-radius: 3px;
			background: var(--color-border);
		}
		.titre-menu {
			display: block;
			margin: 0 0 0.3rem;
			padding: 0 0.6rem;
			font-weight: 700;
		}
		.ligne {
			min-height: 48px;
		}
	}
	@keyframes feuille-entree {
		from {
			transform: translateY(100%);
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.menu-partage {
			animation: none;
		}
	}
</style>
