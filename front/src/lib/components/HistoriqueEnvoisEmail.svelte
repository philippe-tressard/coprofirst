<!--
  L'historique des derniers e-mails envoyés, sous les modèles d'e-mail de
  l'administration.

  Extrait d'`OngletModelesEmail` le 08/10/2026 (#1571) : l'onglet frôlait les
  500 lignes, et ses styles en ligne ne pouvaient passer en classes sans le faire
  déborder. Il lit lui-même sa liste depuis #4428 : sa recherche et son filtre partent
  au serveur, qui garde quatre-vingt-dix jours d'envois. Il n'écrit rien.
-->
<script lang="ts">
	import { onDestroy } from 'svelte';
	import { admin as adminApi } from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { fmtDatetimeShort } from '#lib/date.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { listeFiltree } from '#lib/liste-filtree.ts';

	/** Le plafond d'une recherche (`historique_courriels.ENVOIS_TROUVES_MAX`). */
	const TROUVES_MAX = 100;

	let recherche = '';
	let statut = '';
	const envois = listeFiltree(adminApi.emailsHistorique, () => $t('Chargement impossible'));
	$: envois.demander({ q: recherche, statut });
	onDestroy(envois.annuler);

	$: historique = $envois.recu ?? [];
	$: cherche = !!(recherche.trim() || statut);
</script>

<hr class="separateur-section" />
<h3 class="titre-historique">{$t('📬 Historique des envois')}</h3>
<p class="muted intro-historique">
	{$t(
		'Les 10 derniers e-mails envoyés (ou tentatives). Une recherche ou un filtre lit les 90 jours conservés.',
	)}
</p>
<ReglagesListe>
	<ChampRecherche
		id="recherche-envois"
		bind:valeur={recherche}
		placeholder={$t('Une adresse, un mot du sujet…')}
		dans={$t('destinataire, sujet et modèle')}
	/>
	<ChoixPastilles
		options={[
			{ val: 'succes', label: $t('Envoyés') },
			{ val: 'erreur', label: $t('En échec') },
			{ val: 'ignore', label: $t('Ignorés') },
		]}
		bind:valeur={statut}
		compte={historique.length}
		libelle={$t('Statut')}
		libelleDevant
	/>
</ReglagesListe>
{#if cherche && historique.length >= TROUVES_MAX}
	<p class="muted intro-historique" role="status">
		{$t('Seuls les {limite} plus récents s’affichent : précisez la recherche.', {
			limite: TROUVES_MAX,
		})}
	</p>
{/if}
{#if $envois.chargement || $envois.erreur || historique.length === 0}
	<EtatListe
		chargement={$envois.chargement}
		erreur={$envois.erreur}
		vide={historique.length === 0}
		titreErreur={$t('Impossible d’afficher l’historique d’envoi')}
		titreVide={cherche ? $t('Aucun envoi ne correspond') : $t('Aucun e-mail envoyé')}
		messageVide={cherche
			? $t('Aucun envoi des 90 derniers jours ne réunit ces critères.')
			: $t("L'historique est vide.")}
	/>
{:else}
	<div class="card carte-historique">
		<table class="table table-historique">
			<thead class="sticky-head">
				<tr>
					<th>{$t('Date')}</th><th>{$t('Template')}</th><th>{$t('Destinataire')}</th><th>
						{$t('Sujet')}
					</th><th>{$t('Statut')}</th>
				</tr>
			</thead>
			<tbody>
				{#each historique as h (h.id)}
					<tr>
						<td class="date-envoi">{fmtDatetimeShort(h.cree_le)}</td>
						<td><code class="code-modele">{h.code}</code></td>
						<td class="destinataire" title={h.destinataire}>{h.destinataire}</td>
						<td class="sujet" title={h.sujet}>{h.sujet || '—'}</td>
						<td>
							{#if h.statut === 'succes'}<span class="badge badge-green">✓</span>
							{:else if h.statut === 'erreur'}<span class="badge badge-red" title={h.erreur ?? ''}>
									✗
								</span>
							{:else}<span class="badge badge-gray" title={h.erreur ?? ''}>
									{$t('ignoré')}
								</span>{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}

<style>
	.titre-historique {
		font-size: var(--fs-xl);
		font-weight: 700;
		margin-bottom: 0.75rem;
	}
	.intro-historique {
		font-size: var(--fs-md);
		margin-bottom: 0.75rem;
	}
	.carte-historique {
		overflow: auto;
		max-height: 420px;
	}
	.table-historique {
		font-size: var(--fs-md);
	}
	.date-envoi {
		white-space: nowrap;
	}
	.code-modele {
		font-size: var(--fs-xs);
	}
	.destinataire {
		max-width: 180px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.sujet {
		max-width: 200px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
</style>
