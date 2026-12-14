<!--
  L'historique des derniers e-mails envoyés, sous les modèles d'e-mail de
  l'administration.

  Extrait d'`OngletModelesEmail` le 08/10/2026 (#1571) : l'onglet frôlait les
  500 lignes, et ses styles en ligne ne pouvaient passer en classes sans le faire
  déborder. Le bloc ne lit que ce que l'onglet a chargé — la liste, son état —,
  et n'écrit rien.
-->
<script lang="ts">
	import type { EnvoiEmail } from '#lib/api/index.ts';
	import { fmtDatetimeShort } from '#lib/date.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let historique: EnvoiEmail[] = [];
	export let chargement = true;
	/** Non vide = la liste n'a pas pu être lue : elle ne se dit pas vide. */
	export let erreur = '';
</script>

<hr class="separateur-section" />
<h3 class="titre-historique">{$t('📬 Historique des envois')}</h3>
<p class="muted intro-historique">
	{$t('10 derniers emails envoyés (ou tentatives). Purgé automatiquement après 90 jours.')}
</p>
{#if chargement || erreur || historique.length === 0}
	<EtatListe
		{chargement}
		{erreur}
		vide={historique.length === 0}
		titreErreur={$t('Impossible d’afficher l’historique d’envoi')}
		titreVide={$t('Aucun e-mail envoyé')}
		messageVide={$t("L'historique est vide.")}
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
