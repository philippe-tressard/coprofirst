<!--
  Qui accepte et qui refuse la mesure d'audience (#4257), en tête de l'onglet Télémétrie.
  Des COMPTES ouverts, pas des visites : ni la vue ni le filtre de l'onglet ne les changent.
  Les deux boutons ont la même apparence, comme la question posée aux résidents (#4226).
-->
<script lang="ts">
	import { admin as adminApi } from '#lib/api/index.ts';
	import type { ReponsesMesure } from '#lib/api/index.ts';
	import Modale from '#lib/components/Modale.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	let reponses: ReponsesMesure | null = null;
	let erreur = '';
	let choix: 'acceptent' | 'refusent' | null = null;

	async function charger() {
		try {
			reponses = await adminApi.telemetryReponses();
		} catch (e) {
			erreur = messageErreur(e, $t('Réponses indisponibles pour le moment.'));
		}
	}
	charger();

	$: titre = choix === 'refusent' ? $t('Refusent la mesure') : $t('Acceptent la mesure');
	$: personnes = reponses && choix ? reponses[choix] : [];
</script>

{#if erreur}
	<p class="aide" role="alert">{erreur}</p>
{:else if reponses}
	<div class="reponses">
		<button
			type="button"
			class="btn btn-outline btn-sm"
			disabled={!reponses.acceptent.length}
			on:click={() => (choix = 'acceptent')}
		>
			{$tn('{n} accepte', '{n} acceptent', reponses.acceptent.length, {
				n: fmtNombre(reponses.acceptent.length),
			})}
		</button>
		<button
			type="button"
			class="btn btn-outline btn-sm"
			disabled={!reponses.refusent.length}
			on:click={() => (choix = 'refusent')}
		>
			{$tn('{n} refuse', '{n} refusent', reponses.refusent.length, {
				n: fmtNombre(reponses.refusent.length),
			})}
		</button>
		<span class="text-muted-sm">
			{$t('Sans réponse : {n}', { n: fmtNombre(reponses.sans_reponse) })}
		</span>
	</div>
{/if}

{#if choix}
	<Modale {titre} on:fermer={() => (choix = null)}>
		<div class="modal-body">
			<div class="table-wrap">
				<table class="table">
					<thead>
						<tr><th>{$t('Utilisateur')}</th><th class="nombre">{$t('Réponse du')}</th></tr>
					</thead>
					<tbody>
						{#each personnes as p (p.user_id)}
							<tr>
								<td>{p.nom}</td>
								<td class="nombre text-muted-sm">{fmtDate(p.repondu_le)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		</div>
	</Modale>
{/if}

<style>
	.reponses {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
	}
	/*  Au doigt : une cible de 44 px (socle 11 §10). */
	@media (max-width: 480px) {
		.reponses button {
			min-height: 44px;
		}
	}
</style>
