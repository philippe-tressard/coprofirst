<!--
  Admin › Personnes › AUDIT LOTS — quel compte est relié à quel lot, pour repérer et retirer
  une affectation erronée ; puis deux relevés qui posent la même question ailleurs.

  Un bandeau par compte (arbitrage n° 142), ses lots écrits à côté du nom : l'erreur se
  repère sans rien ouvrir, le bandeau ne s'ouvre que pour la corriger. Un seul déplié à la
  fois, relevés compris (n° 17) ; le seul compte d'une recherche s'ouvre sans clic.
-->
<script lang="ts">
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { confirmer, SUPPRESSION } from '#lib/confirmation.ts';
	import { onMount } from 'svelte';
	import { admin as adminApi, type LienCompteLot } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { toast } from '#lib/components/Toast.svelte';
	import { siteNomStore } from '#lib/stores/pageConfig.ts';
	import BauxSansLocataire from '#lib/components/BauxSansLocataire.svelte';
	import ReclassementTickets from '#lib/components/ReclassementTickets.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { basculer, ouvertOuSeul, rouvertParUneAutreListe } from '#lib/accordeon.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import { contientTousLesMots } from '#lib/texte.ts';
	import { libelleStatut } from '#lib/roles.ts';
	import { typeLienAbrege } from '#lib/liens-lot.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	$: _siteNom = $siteNomStore;

	let rows: LienCompteLot[] = [];
	let loading = true;
	let filtre = '';
	let deletingUserId: number | null = null;
	/** Le bandeau choisi : un compte (son id) ou un relevé. `undefined` : aucun clic encore. */
	let choix: number | 'baux' | 'dossiers' | null | undefined = undefined;

	async function charger() {
		loading = true;
		try {
			rows = await adminApi.auditUserLots();
		} catch (e) {
			toast('error', messageErreur(e, $t('Erreur chargement')));
		} finally {
			loading = false;
		}
	}

	async function supprimer(ul: LienCompteLot) {
		if (
			!(await confirmer(
				SUPPRESSION(
					$t("L'association de « {nom} » avec {lot} ({batiment}).", {
						nom: ul.user_nom,
						lot: ul.lot_nom,
						batiment: ul.batiment,
					}),
				),
			))
		)
			return;
		try {
			await adminApi.supprimerUserLot(ul.user_lot_id);
			toast('success', $t('Association supprimée'));
			rows = rows.filter((r) => r.user_lot_id !== ul.user_lot_id);
		} catch (e) {
			toast('error', messageErreur(e, $t('Erreur suppression')));
		}
	}

	async function supprimerToutesPourUtilisateur(g: {
		user_id: number;
		user_nom: string;
		lots: LienCompteLot[];
	}) {
		if (!g.lots.length) return;
		if (
			!(await confirmer(
				SUPPRESSION(
					$t('{n} association(s) de « {nom} » à ses lots.', {
						n: g.lots.length,
						nom: g.user_nom,
					}),
				),
			))
		)
			return;
		deletingUserId = g.user_id;
		try {
			const results = await Promise.allSettled(
				g.lots.map((ul) => adminApi.supprimerUserLot(ul.user_lot_id)),
			);
			const ok = results.filter((r) => r.status === 'fulfilled').length;
			const ko = results.length - ok;
			if (ok > 0) {
				const idsToDelete = new Set<number>();
				results.forEach((r, idx) => {
					if (r.status === 'fulfilled') idsToDelete.add(g.lots[idx].user_lot_id);
				});
				rows = rows.filter((r) => !idsToDelete.has(r.user_lot_id));
			}
			if (ko === 0) {
				toast('success', $t('{n} association(s) supprimée(s)', { n: ok }));
			} else {
				// Rechargement pour garder un état cohérent si suppression partielle.
				await charger();
				toast('error', $t('{ko} suppression(s) en échec ({ok} réussie(s))', { ko, ok }));
			}
		} catch (e) {
			toast('error', messageErreur(e, $t('Erreur suppression en masse')));
		} finally {
			deletingUserId = null;
		}
	}

	$: grouped = (() => {
		const map = new Map<
			number,
			{ user_id: number; user_nom: string; user_statut: string; lots: LienCompteLot[] }
		>();
		for (const r of filtered) {
			if (!map.has(r.user_id))
				map.set(r.user_id, {
					user_id: r.user_id,
					user_nom: r.user_nom,
					user_statut: r.user_statut,
					lots: [],
				});
			map.get(r.user_id)!.lots.push(r);
		}
		return [...map.values()].sort((a, b) => a.user_nom.localeCompare(b.user_nom));
	})();

	$: filtered = rows.filter((r) =>
		contientTousLesMots([r.user_nom, r.lot_nom, r.batiment], filtre),
	);

	const autreListe = rouvertParUneAutreListe(
		() => choix,
		(c) => (choix = c),
	);
	$: autreListe(filtre);

	$: releve = choix === 'baux' || choix === 'dossiers' ? choix : null;
	$: compteOuvert = releve
		? null
		: (ouvertOuSeul(grouped, choix, (g, id) => g.user_id === id)?.user_id ?? null);
	const plier = (lequel: number | 'baux' | 'dossiers') =>
		(choix = basculer<number | 'baux' | 'dossiers'>(releve ?? compteOuvert, lequel));

	/** « Appartement 12 (lot 110) · Bât. 3, Parking 5 (lot 902) » : ce qui se relit d'un regard. */
	const lotsEnClair = (lots: LienCompteLot[]) =>
		lots
			.map((l) => (l.batiment === '—' ? l.lot_nom : `${l.lot_nom}${SEPARATEUR.point}${l.batiment}`))
			.join(', ');

	onMount(charger);
</script>

<svelte:head><title>{$t('Audit associations lots')} — {_siteNom}</title></svelte:head>

<p class="intro">
	{$t(
		"Liste toutes les associations utilisateur ↔ lot actives. Permet de repérer et supprimer les affectations erronées (faux positifs de l'auto-match).",
	)}
</p>

<div class="barre-filtre">
	<ChampRecherche
		id="audit-lots-recherche"
		bind:valeur={filtre}
		placeholder={$t('Nom, lot ou bâtiment…')}
		dans={$t('nom du compte, porte ou place, n° de lot et bâtiment')}
	>
		<span class="compte">
			{$tn('{n} association', '{n} associations', filtered.length)}{SEPARATEUR.tiret}{$tn(
				'{n} utilisateur',
				'{n} utilisateurs',
				grouped.length,
			)}
		</span>
	</ChampRecherche>
</div>

{#if loading}
	<EtatListe chargement />
{:else if grouped.length === 0}
	<p class="muted">{$t('Aucune association trouvée.')}</p>
{:else}
	{#each grouped as g (g.user_id)}
		<SectionRepliee
			titre={g.user_nom}
			precision={lotsEnClair(g.lots)}
			compte={g.lots.length}
			ouvert={compteOuvert === g.user_id}
			surBascule={() => plier(g.user_id)}
			enSerie
		>
			<span slot="etat" class="badge badge-gray statut-compte">
				{libelleStatut(g.user_statut, $t)}
			</span>
			<div class="card carte-compte">
				<div class="entete-compte">
					<button
						class="btn btn-sm btn-outline suppr-tout"
						disabled={deletingUserId === g.user_id}
						on:click={() => supprimerToutesPourUtilisateur(g)}
					>
						{deletingUserId === g.user_id
							? $t('Suppression…')
							: $t('Supprimer les {n} associations', { n: g.lots.length })}
					</button>
				</div>
				<table class="table table-lots">
					<colgroup>
						<col class="col-40" /><col class="col-20" /><col class="col-25" /><col class="col-15" />
					</colgroup>
					<thead>
						<tr>
							<th>{$t('Lot')}</th><th>{$t('Bâtiment')}</th><th>
								{$t('Lien')}
							</th><th></th>
						</tr>
					</thead>
					<tbody>
						{#each g.lots as ul (ul.user_lot_id)}
							<tr>
								<td class="nom-lot">{ul.lot_nom}</td>
								<td>{ul.batiment}</td>
								<td><span class="badge badge-blue">{$t(typeLienAbrege(ul.type_lien))}</span></td>
								<td class="cellule-action">
									<button
										class="btn-icon-danger"
										aria-label={$t('Supprimer cette association')}
										title={$t('Supprimer cette association')}
										on:click={() => supprimer(ul)}
									>
										<IconeAction icone="trash-2" />
									</button>
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		</SectionRepliee>
	{/each}
{/if}

<!--  🔴 Le relevé des baux non rattachés vient APRÈS les associations user↔lot
      (#808) : les deux disent « qui est relié à quoi », et cet onglet est
      l'endroit où l'on vient poser cette question. En faire un onglet séparé
      aurait dispersé la même intention sur deux écrans.

      ⚠️ Ce sont bien DEUX notions : `UserLot` relie un compte à un LOT, le bail
      relie un compte à un CONTRAT. Un locataire peut avoir l'un sans l'autre —
      c'est justement ce que ce relevé donne à voir. -->
<BauxSansLocataire ouvert={releve === 'baux'} surBascule={() => plier('baux')} />

<!--  Le second relevé de cet onglet, et le même parti pris : il PROPOSE, il
      n'écrit rien. Voir son en-tête pour le pourquoi. -->
<ReclassementTickets ouvert={releve === 'dossiers'} surBascule={() => plier('dossiers')} />

<style>
	.intro {
		color: var(--color-text-muted);
		font-size: var(--fs-base);
		margin: 0 0 1rem;
	}
	.barre-filtre {
		display: flex;
		gap: 0.5rem;
		align-items: center;
		margin-bottom: 1rem;
		flex-wrap: wrap;
	}
	.compte {
		color: var(--color-text-muted);
		font-size: var(--fs-md);
	}
	.carte-compte {
		padding: 0.75rem 1rem;
	}
	.entete-compte {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		margin-bottom: 0.4rem;
	}
	.statut-compte {
		font-size: var(--fs-xs);
	}
	.suppr-tout {
		margin-left: auto;
	}
	.table-lots {
		table-layout: fixed;
		width: 100%;
		margin: 0;
	}
	/*  Le nom dit déjà la nature (#3975) : il passe à la ligne au lieu de chevaucher. */
	.nom-lot {
		white-space: normal;
		overflow-wrap: break-word;
	}
	.col-40 {
		width: 40%;
	}
	.col-25 {
		width: 25%;
	}
	.col-20 {
		width: 20%;
	}
	.col-15 {
		width: 15%;
	}
	.cellule-action {
		text-align: right;
	}
</style>
