<script lang="ts">
	/**
	 * **Utilisateurs les plus actifs** — un bloc de la section « Fréquentation » de
	 * l'onglet Télémétrie, comme `TopPages` et `CanauxAcces` : sorti de
	 * `FrequentationTelemetrie` le 10/12/2026 (#3301), que sa traduction faisait passer
	 * au-dessus du plafond de modularité. Le serveur rend la liste (`top_users`) ; le
	 * profil se dit par `libelleStatut` (#lib/roles), le bâtiment comme partout.
	 */
	import PanneauTelemetrie from '#lib/components/PanneauTelemetrie.svelte';
	import type { UtilisateurActif } from '#lib/api/index.ts';
	import { fmtDatetimeShort } from '#lib/date.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import { libelleStatut } from '#lib/roles.ts';
	import { t } from '#lib/i18n/index.ts';

	export let utilisateurs: UtilisateurActif[] = [];
</script>

{#if utilisateurs.length > 0}
	<PanneauTelemetrie titre={$t('🏅 Utilisateurs les plus actifs')} niveau="bloc">
		<div class="table-wrap">
			<table class="table">
				<thead>
					<tr>
						<th>{$t('Utilisateur')}</th><th>{$t('Type')}</th><th>{$t('Bâtiment')}</th>
						<th class="nombre">{$t('Vues')}</th><th class="nombre">{$t('Pages diff.')}</th>
						<th class="nombre">{$t('Dernière connexion')}</th>
					</tr>
				</thead>
				<tbody>
					{#each utilisateurs as u (u.nom)}
						<tr>
							<td>{u.nom}</td>
							<td class="text-muted-sm">{u.statut ? libelleStatut(u.statut, $t) : '—'}</td>
							<td class="text-muted-sm">
								{u.batiment_id ? $t('Bât. {batiment}', { batiment: u.batiment_id }) : '—'}
							</td>
							<td class="nombre">{fmtNombre(u.total)}</td>
							<td class="nombre text-muted-sm">{fmtNombre(u.pages)}</td>
							<td class="nombre text-muted-sm">
								{u.derniere_connexion ? fmtDatetimeShort(u.derniere_connexion) : '—'}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	</PanneauTelemetrie>
{/if}
