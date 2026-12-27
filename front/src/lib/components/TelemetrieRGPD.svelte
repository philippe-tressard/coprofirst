<!--
  **Les droits RGPD sur SA télémétrie** — accord (`AccordMesure`, #4226), portabilité,
  effacement.

  ## Pourquoi ce composant (#835, 08/09/2026)

  Extrait de `profil/+page.svelte` quand le garde-fou de modularité a refusé de
  le laisser grossir (739 → 754 lignes). Le refus disait vrai : cent onze lignes,
  cinq variables d'état, trois appels d'API et aucun lien avec le reste de la
  page — celle-ci en portait pourtant tout l'état.

  Les trois routes servies vivent elles-mêmes à part depuis le même lot
  (`routers/auth_telemetrie.py`), pour la même raison : elles ne parlent pas
  d'authentification.

  ⚠️ **Aucune prop.** Le composant parle directement à l'API ; la page n'a rien à lui dire.
-->
<script lang="ts">
	import { auth as authApi } from '#lib/api/index.ts';
	import AccordMesure from '#lib/components/AccordMesure.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { enregistrerFichier } from '#lib/fichiers.ts';
	import { t } from '#lib/i18n/index.ts';

	let deletingTelemetrie = false;
	let exportingTelemetrie = false;
	let confirmDeleteTelemetrie = false;
</script>

<div class="bloc-telemetrie">
	<h3 class="titre-telemetrie">{$t('Mesure d’audience')}</h3>
	<AccordMesure />
	<p class="note-telemetrie">
		{$t(
			"Les erreurs, les durées d'affichage et les formulaires ouverts ou envoyés sont comptés sans lien avec votre compte, sauf si vous refusez : plus rien n'est alors envoyé tant que vous êtes connecté.",
		)}
	</p>

	<div class="actions-telemetrie">
		<button
			type="button"
			class="btn btn-sm btn-telemetrie"
			disabled={exportingTelemetrie}
			on:click={async () => {
				exportingTelemetrie = true;
				try {
					const data = await authApi.exportTelemetrie();
					const json = JSON.stringify(data, null, 2);
					enregistrerFichier(
						new Blob([json], { type: 'application/json' }),
						'mes-donnees-telemetrie.json',
					);
					toast('success', $t('Export téléchargé.'));
				} catch {
					toast('error', $t("Erreur lors de l'export."));
				}
				exportingTelemetrie = false;
			}}
		>
			📥 {$t('Exporter mes données de navigation')}
		</button>

		{#if !confirmDeleteTelemetrie}
			<button
				type="button"
				class="btn btn-sm btn-danger btn-telemetrie"
				on:click={() => (confirmDeleteTelemetrie = true)}
			>
				🗑️ {$t('Effacer mes données de navigation')}
			</button>
		{:else}
			<span class="confirmation">
				<strong class="danger">{$t('Confirmer ?')}</strong>
				<button
					type="button"
					class="btn btn-sm btn-danger btn-telemetrie"
					disabled={deletingTelemetrie}
					on:click={async () => {
						deletingTelemetrie = true;
						try {
							await authApi.effacerTelemetrie();
							toast('success', $t('Données de navigation effacées.'));
						} catch {
							toast('error', $t('Erreur lors de la suppression.'));
						}
						deletingTelemetrie = false;
						confirmDeleteTelemetrie = false;
					}}
				>
					{$t('Oui, effacer')}
				</button>
				<button
					type="button"
					class="btn btn-sm btn-telemetrie"
					on:click={() => (confirmDeleteTelemetrie = false)}
				>
					{$t('Annuler')}
				</button>
			</span>
		{/if}
	</div>
</div>

<style>
	.bloc-telemetrie {
		margin-top: 1rem;
		padding-top: 0.75rem;
		border-top: 1px solid var(--color-warning-bordure);
	}
	.titre-telemetrie {
		margin: 0 0 0.5rem;
		font-size: var(--fs-md);
		font-weight: 600;
	}
	.note-telemetrie {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin: 0.75rem 0;
	}
	.actions-telemetrie {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
	}
	.btn-telemetrie {
		font-size: var(--fs-sm);
	}
	.confirmation {
		display: inline-flex;
		gap: 0.35rem;
		align-items: center;
		font-size: var(--fs-sm);
	}
	.danger {
		color: var(--color-danger);
	}
</style>
