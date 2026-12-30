<!--
  Le stock du conseil (#4370) : ce qui reste par type et par bâtiment, l'entrée en stock, et
  l'état complet à envoyer au syndic. Ce ne sont pas d'autres badges : chaque ligne ouvre les
  siens dans la liste d'en dessous, où ils se corrigent.

  « À initialiser » n'est pas zéro : personne n'a compté.
-->
<script lang="ts">
	import {
		stockBadges,
		type ApercuDiffusion as ApercuEnvoi,
		type LigneStock,
		type StockBadges,
	} from '#lib/api/index.ts';
	import ApercuDiffusion from '#lib/components/ApercuDiffusion.svelte';
	import Badge from '#lib/components/Badge.svelte';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { cleStock, etatStock } from '#lib/demandes-acces.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import AjoutStock from './AjoutStock.svelte';

	export let stock: StockBadges | null = null;
	export let erreur = '';
	/** Les badges de cette ligne, dans la liste. */
	export let onVoir: (ligne: LigneStock) => void;
	/** Le stock vient d'être complété : les demandes et la liste le relisent. */
	export let onAjoute: (maj: StockBadges) => void;
	export let onEnvoye: (maj: StockBadges) => void;
	/** Le type dont on ouvre l'entrée en stock ; `''` : tous ; `null` : refermée. */
	export let ajout: string | null = null;

	let apercu: ApercuEnvoi | null = null;
	let fenetre = false;
	let lecture = false;
	let envoi = false;

	$: bas = stock?.lignes.filter((l) => l.bas) ?? [];

	async function relire() {
		fenetre = true;
		lecture = true;
		apercu = null;
		const lu = await tenter(async () => {
			apercu = { canaux: [await stockBadges.apercu()], attribues_a_la_creation: [] };
		});
		lecture = false;
		if (!lu) fenetre = false;
	}

	async function envoyer() {
		//  L'aperçu a dit pourquoi rien ne peut partir : il n'y a rien à envoyer.
		if (!apercu?.canaux.some((c) => c.actif)) {
			fenetre = false;
			return;
		}
		envoi = true;
		const fait = await tenter(async () => {
			onEnvoye(await stockBadges.envoyer());
		}, $t('Stock envoyé au syndic'));
		envoi = false;
		if (fait) fenetre = false;
	}

	/** « 3 » ; pas compté mais des badges connus : « 15 dans la liste ». */
	function nombre(l: LigneStock): string {
		if (l.compte || l.sans_batiment) return fmtNombre(l.nombre);
		return l.nombre ? $t('{n} dans la liste', { n: fmtNombre(l.nombre) }) : '';
	}
</script>

<section class="card bloc">
	<h2 class="section-title">{$t('Stock')}</h2>
	<EtatListe
		chargement={!stock && !erreur}
		{erreur}
		titreErreur={$t('Impossible d’afficher le stock')}
	>
		{#if stock}
			{#if bas.length}
				<div class="alerte">
					<EncartAvertissement role="note">
						<strong>{$t('C’est le moment de commander.')}</strong>
						<ul>
							{#each bas as l (cleStock(l))}
								<li>
									{$tn('{stock} : {n} restant', '{stock} : {n} restants', l.nombre, {
										stock: l.libelle,
										n: fmtNombre(l.nombre),
									})}
								</li>
							{/each}
						</ul>
					</EncartAvertissement>
				</div>
			{/if}
			<ul class="liste-bordee">
				{#each stock.lignes as l (cleStock(l))}
					{@const etat = !l.sans_batiment
						? etatStock(l, $t)
						: l.nombre
							? { label: $t('À corriger'), badge: 'badge-orange' }
							: null}
					<li>
						<button type="button" class="ligne-cliquable ligne" on:click={() => onVoir(l)}>
							<span class="nom">
								{l.libelle}
								{#if l.en_attente}
									<span class="text-muted-sm">
										{$tn('{n} demande en attente', '{n} demandes en attente', l.en_attente, {
											n: fmtNombre(l.en_attente),
										})}
									</span>
								{/if}
							</span>
							{#if etat}<Badge teinte={etat.badge}>{etat.label}</Badge>{/if}
							{#if nombre(l)}<strong>{nombre(l)}</strong>{/if}
						</button>
					</li>
				{/each}
			</ul>
			{#if stock.a_initialiser}
				<p class="aide note">
					{$t('Aucune alerte ne part pour un stock à initialiser : personne ne l’a encore compté.')}
				</p>
			{/if}
			<div class="actions-onglet gestes">
				<button
					type="button"
					class="btn"
					class:btn-primary={stock.a_initialiser}
					class:btn-outline={!stock.a_initialiser}
					aria-expanded={ajout !== null}
					on:click={() => (ajout = ajout === null ? '' : null)}
				>
					{stock.a_initialiser ? $t('Initialiser le stock') : $t('+ Ajouter au stock')}
				</button>
				<button type="button" class="btn btn-outline" on:click={relire}>
					{$t('Envoyer le stock au syndic')}
				</button>
				{#if stock.dernier_envoi_le}
					<span class="text-muted-sm">
						{$t('Envoyé au syndic le {date}', { date: fmtDate(stock.dernier_envoi_le) })}
					</span>
				{/if}
			</div>
			{#if ajout !== null}
				{#key ajout}
					<AjoutStock
						{stock}
						type={ajout}
						onAnnuler={() => (ajout = null)}
						onAjoute={(maj) => {
							ajout = null;
							onAjoute(maj);
						}}
					/>
				{/key}
			{/if}
		{/if}
	</EtatListe>
</section>

{#if fenetre}
	<ApercuDiffusion
		{apercu}
		chargement={lecture}
		{envoi}
		libelleRetour={$t('Retour au stock')}
		libelleSansEnvoi={$t('Fermer')}
		on:envoyer={envoyer}
		on:retour={() => (fenetre = false)}
		on:annuler={() => (fenetre = false)}
	/>
{/if}

<style>
	.bloc {
		padding: 1.25rem;
		margin-top: 1rem;
	}
	.alerte {
		margin-bottom: 0.75rem;
	}
	.alerte ul {
		margin: 0.2rem 0 0;
		padding-left: 1.2rem;
	}
	.ligne {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		font-size: var(--fs-md);
		color: inherit;
	}
	.nom {
		flex: 1;
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.nom .text-muted-sm {
		display: block;
	}
	.note {
		margin: 0.5rem 0 0;
	}
	.gestes {
		align-items: center;
		margin: 0.75rem 0 0;
	}
	@media (hover: hover) and (pointer: fine) {
		.ligne:hover {
			background: var(--color-neutre-fond);
		}
	}
</style>
