<!--
  TransfertsVerses.svelte — les transferts de courriel versés dans cette
  affaire, et les gestes qui les défont (#1482, 30/09/2026).

  Un fil transféré à l'adresse des affaires y entre en autant de Suites que de
  messages. Versé au mauvais endroit, il s'ANNULE, se DÉPLACE vers une autre
  affaire, ou devient une AFFAIRE NEUVE — en un geste. La règle est au serveur
  (`api/app/utils/versement_transfert.py`) ; cet écran ne rejoue rien :

  - la liste ne contient que les transferts que le lecteur peut défaire —
    celui qui a transféré, ou l'administrateur ; vide, le bloc ne se rend pas ;
  - `bloque` dit pourquoi un transfert ne se défait pas ENCORE — un transfert
    suivant, toujours défaisable, le retient —, et ses boutons disparaissent :
    on ne propose pas un geste refusé — au plus un transfert à la fois les
    porte. Celui que plus rien ne rouvrira (une suite écrite depuis, un
    suivant validé) n'est pas dans la liste (14/10/2026) : il y restait sous
    « Ne peut plus être défait », avec « Valider » pour seul bouton ;
  - `peut_deplacer` : déplacer exige de modérer ;
  - « Garder ici » (« Valider le transfert » du 13/10/2026 — « si c'est ok et
    pour faire disparaître ces boutons ») : le transfert reste versé, quitte la
    liste et ne se défait plus. Offert aussi sur un transfert retenu par un suivant.

  🔴 La QUESTION d'abord, le déplacement en geste principal (12/11/2026). Un
  courriel « incendie » transféré a créé TK-330672 ; il devait rejoindre
  TK-E00057. « Valider le transfert » était le bouton plein, en premier — il
  GARDE le courriel où il est, et pour toujours —, « Déplacer » un bouton
  discret qui ouvrait une recherche sans bouton pour conclure : le geste
  définitif a été touché à la place de l'autre. Désormais :

  - « Ce courriel est-il dans la bonne affaire ? » en tête, et le choix d'une
    autre affaire OUVERT d'emblée — un transfert qui a créé l'affaire le dit ;
  - le bouton principal, seul plein, NOMME sa destination — « Déplacer vers
    #TK-… · titre » — et reste inactif tant qu'aucune n'est choisie ;
  - « Garder ici », « En faire une nouvelle affaire » et « Annuler le
    transfert » sont secondaires, et chacun se confirme en disant ce qu'il fait.

  🔴 Rendu sur la fiche ET dans la carte dépliée de la liste (01/10/2026). Il
  n'était que sur la fiche, « là que mène la notification » — et la carte n'a
  aucun lien vers la fiche : son 🔗 COPIE l'adresse. Un transfert versé par
  erreur sur TK-109008 ne se défaisait donc que si l'on retrouvait la
  notification ou le journal des relèves. Le coût est une lecture par
  dépliage, comme le fil ; vide, le bloc ne rend rien.

  `encadre={false}` dans la carte : pas de carte dans la carte (#425), le titre
  descend d'un cran sous celui de la carte.
-->
<script lang="ts">
	import { createEventDispatcher, onMount } from 'svelte';
	import { tickets as ticketsApi } from '#lib/api/index.ts';
	import type { AffaireLiee, AffaireVisee, TransfertVerse } from '#lib/api/types.ts';
	import ChoixAffaire from '#lib/components/ChoixAffaire.svelte';
	import Icon from '#lib/components/Icon.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { confirmer } from '#lib/confirmation.ts';
	import { fmtDatetime } from '#lib/date.ts';
	import { TICKET } from '#lib/entites/ticket.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	export let ticketId: number;
	/** `false` dans la carte d'une liste : pas de carte dans la carte (#425). */
	export let encadre = true;

	/** L'affaire a changé sous les yeux : la page recharge ce qu'elle montre. */
	const dispatch = createEventDispatcher<{ change: void }>();

	//  Le nom de l'objet vient de sa déclaration (`TICKET`), traduit au rendu (#3300).
	//  ⚠️ Le TransfertVerse s'appelle `transfert`, jamais `t` : `t` est la traduction.
	$: libelleAffaire = $t(TICKET.libelle);
	$: affaire = libelleAffaire.toLowerCase();

	let transferts: TransfertVerse[] = [];
	/** L'affaire choisie pour chaque transfert : rien ne part avant le bouton. */
	let cibles: Record<number, AffaireLiee> = {};
	let enCours = false;

	async function charger() {
		try {
			transferts = await ticketsApi.transferts(ticketId);
		} catch (e) {
			//  Dit, jamais avalé : sans la liste, on ne saurait pas qu'un geste existe.
			toast('error', messageErreur(e));
		}
	}

	onMount(charger);

	const suites = (transfert: TransfertVerse) => $tn('{n} suite', '{n} suites', transfert.suites);

	//  « Les 3 suites versées » / « La suite versée » — et le verbe qui s'accorde : une
	//  phrase entière par accord (`$tn`), l'anglais ne s'accorde pas comme le français.

	/** Ce qui arrive à l'affaire ouverte, dit avant le geste. */
	function ceQuiReste(transfert: TransfertVerse): string {
		return transfert.affaire_creee
			? $t('Cette {objet}, créée par le transfert, sera archivée.', { objet: affaire })
			: $tn(
					'La suite versée par ce transfert quittera cette {objet}.',
					'Les {n} suites versées par ce transfert quitteront cette {objet}.',
					transfert.suites,
					{ objet: affaire },
				);
	}

	/** Ce que fera le bouton principal, dit SOUS lui dès qu'une affaire est choisie. */
	function ceQueFaitDeplacer(transfert: TransfertVerse, a: AffaireLiee): string {
		const vers = $tn(
			'La suite versée par ce transfert rejoindra {numero}, sans doubler ce qui y est déjà.',
			'Les {n} suites versées par ce transfert rejoindront {numero}, sans doubler ce qui y est déjà.',
			transfert.suites,
			{ numero: a.numero },
		);
		return transfert.affaire_creee ? `${vers} ${ceQuiReste(transfert)}` : vers;
	}

	function choisir(transfert: TransfertVerse, a: AffaireLiee) {
		cibles = { ...cibles, [transfert.id]: a };
	}

	async function geste(appel: () => Promise<AffaireVisee>, fait: string) {
		enCours = true;
		try {
			const visee = await appel();
			toast('success', fait);
			cibles = {};
			if (visee.ticket_id !== ticketId) {
				//  Une navigation complète : la fiche charge au montage, et SvelteKit
				//  garderait ce composant pour un autre identifiant.
				window.location.href = `/tickets/${visee.ticket_id}`;
				return;
			}
			await charger();
			dispatch('change');
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enCours = false;
		}
	}

	/** Le geste principal : il nomme sa destination, il ne se confirme donc pas. */
	async function deplacer(transfert: TransfertVerse, a: AffaireLiee) {
		await geste(
			() => ticketsApi.deplacerTransfert(ticketId, transfert.id, a.id),
			$t('Transfert déplacé vers {numero}', { numero: a.numero }),
		);
	}

	async function annuler(transfert: TransfertVerse) {
		const ok = await confirmer({
			titre: $t('Annuler le transfert'),
			message: `${ceQuiReste(transfert)} ${$t('Le fil pourra être transféré de nouveau.')}`,
			libelleConfirmer: $t('Annuler le transfert'),
			libelleAnnuler: $t('Garder'),
			danger: true,
		});
		if (ok)
			await geste(
				() => ticketsApi.annulerTransfert(ticketId, transfert.id),
				$t('Transfert annulé'),
			);
	}

	/** Garder ici est DÉFINITIF : la confirmation le dit, et dit l'affaire à part. */
	async function garder(transfert: TransfertVerse) {
		const aPart = transfert.affaire_creee
			? ` ${$t('Le courriel restera une {objet} à part : il ne pourra plus rejoindre une autre {objet}.', { objet: affaire })}`
			: '';
		const ok = await confirmer({
			titre: $t('Garder ici'),
			message: `${$t('Le courriel reste dans cette {objet}.', { objet: affaire })}${aPart} ${$t('C’est définitif : ce transfert quitte cette liste et ne pourra plus être annulé ni déplacé.')}`,
			libelleConfirmer: $t('Garder ici'),
			libelleAnnuler: $t('Revenir'),
		});
		if (ok)
			await geste(
				() => ticketsApi.validerTransfert(ticketId, transfert.id),
				$t('Courriel gardé dans cette {objet}', { objet: affaire }),
			);
	}

	async function versNouvelle(transfert: TransfertVerse) {
		const ok = await confirmer({
			titre: $t(TICKET.libelleNouveau),
			message: `${ceQuiReste(transfert)} ${$t('Une {objet} neuve les reçoit, décrite par le premier message, au nom de son auteur.', { objet: affaire })}`,
			libelleConfirmer: $t('Créer'),
			libelleAnnuler: $t('Revenir'),
		});
		if (ok)
			await geste(
				() => ticketsApi.deplacerTransfert(ticketId, transfert.id, null),
				$t('{Objet} créée', { Objet: libelleAffaire }),
			);
	}
</script>

{#if transferts.length > 0}
	<section
		class="transferts"
		class:card={encadre}
		class:colonne-lecture={encadre}
		class:dans-carte={!encadre}
		aria-labelledby="transferts-titre-{ticketId}"
	>
		<h2 id="transferts-titre-{ticketId}" class="transferts-titre">
			<Icon name="inbox" size={16} />
			{$t('Transferts de courriel')}
		</h2>
		{#each transferts as transfert (transfert.id)}
			{@const cible = cibles[transfert.id]}
			<div class="transfert">
				<p class="transfert-quoi">
					{fmtDatetime(transfert.cree_le)}{SEPARATEUR.tiret}{$t('transféré par {nom}', {
						nom: transfert.transfere_par_nom,
					})}{SEPARATEUR.point}{suites(transfert)}{transfert.affaire_creee
						? `${SEPARATEUR.point}${$t('{objet} créée', { objet: affaire })}`
						: ''}
				</p>
				{#if transfert.bloque}
					<!--  Retenu par un suivant : rien ne se déplace, seul « Garder ici » reste. -->
					<p class="aide">
						{$t('Ne se défait pas encore : {motif}.', { motif: transfert.bloque })}
					</p>
					<div class="transfert-gestes">
						<button
							type="button"
							class="btn btn-outline btn-sm"
							disabled={enCours}
							on:click={() => garder(transfert)}
						>
							{$t('Garder ici')}
						</button>
					</div>
				{:else}
					<div
						class="transfert-decision"
						role="group"
						aria-labelledby="transfert-{transfert.id}-question"
					>
						<p id="transfert-{transfert.id}-question" class="transfert-question">
							{$t('Ce courriel est-il dans la bonne {objet} ?', { objet: affaire })}
						</p>
						{#if transfert.affaire_creee}
							<p class="aide">
								{$t(
									'Ce transfert a créé cette {objet}. S’il concerne une {objet} existante, choisissez-la ci-dessous ; sinon, il restera une {objet} à part.',
									{ objet: affaire },
								)}
							</p>
						{/if}
						{#if transfert.peut_deplacer}
							<ChoixAffaire
								id="transfert-{transfert.id}-cible"
								libelle={$t('Sinon, la bonne {objet}', { objet: affaire })}
								exclure={[ticketId]}
								sansCloses
								on:choisir={(e) => choisir(transfert, e.detail)}
							/>
							<button
								type="button"
								class="btn btn-primary transfert-deplacer"
								disabled={enCours || !cible}
								on:click={() => cible && deplacer(transfert, cible)}
							>
								{#if cible}
									<Icon name="arrow-right" size={16} />
									<span>
										{$t('Déplacer vers')}
										<span class="numero">#{cible.numero}</span>{SEPARATEUR.point}<span
											class="titre"
										>
											{cible.titre}
										</span>
									</span>
								{:else}
									{$t('Déplacer vers l’{objet} choisie', { objet: affaire })}
								{/if}
							</button>
							{#if cible}
								<p class="aide">{ceQueFaitDeplacer(transfert, cible)}</p>
							{/if}
						{/if}
					</div>
					<!--  Les autres issues, secondaires : chacune se confirme. -->
					<div class="transfert-gestes transfert-autres">
						<button
							type="button"
							class="btn btn-outline btn-sm"
							disabled={enCours}
							on:click={() => garder(transfert)}
						>
							{$t('Garder ici')}
						</button>
						{#if transfert.peut_deplacer && !transfert.affaire_creee}
							<button
								type="button"
								class="btn btn-outline btn-sm"
								disabled={enCours}
								on:click={() => versNouvelle(transfert)}
							>
								{$t('En faire une nouvelle {objet}', { objet: affaire })}
							</button>
						{/if}
						<button
							type="button"
							class="btn btn-outline btn-sm"
							disabled={enCours}
							on:click={() => annuler(transfert)}
						>
							{$t('Annuler le transfert')}
						</button>
					</div>
				{/if}
			</div>
		{/each}
	</section>
{/if}

<style>
	.transferts {
		margin-bottom: 1rem;
	}
	/*  Dans la carte : posé comme le fil qu'il précède (`.tk-fil`), un filet
	    au-dessus au lieu d'un cadre, et le titre au corps d'une section. */
	.dans-carte {
		margin: 0.9rem 0 0;
		padding-top: 0.75rem;
		border-top: 1px solid var(--color-border);
	}
	.dans-carte .transferts-titre {
		font-size: var(--fs-md);
	}
	.transferts-titre {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-size: var(--fs-lg);
		font-weight: 600;
		margin: 0 0 0.5rem;
	}
	.transfert + .transfert {
		margin-top: 0.75rem;
		padding-top: 0.75rem;
		border-top: 1px solid var(--color-border);
	}
	.transfert-quoi {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
		margin: 0 0 0.4rem;
	}
	/*  La décision tient dans une colonne lisible : la question, le choix, puis
	    le bouton qui conclut — dans l'ordre où on les lit. */
	.transfert-decision {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
		max-width: 36rem;
	}
	.transfert-question {
		margin: 0;
		font-weight: 600;
	}
	.transfert-decision .aide {
		margin: 0;
	}
	/*  Le bouton principal NOMME sa destination : il prend la colonne, et un
	    titre long passe à la ligne au lieu de pousser le bord. */
	.transfert-deplacer {
		align-self: stretch;
		justify-content: flex-start;
		gap: 0.5rem;
		min-height: 44px;
		text-align: left;
	}
	.transfert-deplacer .numero {
		font-weight: 700;
		font-variant-numeric: tabular-nums;
	}
	.transfert-deplacer .titre {
		font-weight: 400;
	}
	.transfert-gestes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}
	/*  Séparées de la décision par un filet : elles ne déplacent rien. */
	.transfert-autres {
		margin-top: 0.75rem;
		padding-top: 0.6rem;
		border-top: 1px dashed var(--color-border);
		max-width: 36rem;
	}
</style>
