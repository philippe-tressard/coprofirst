<!--
  **Les Vigik et télécommandes d'un bail, sous son lot** (#3955) : où est chaque badge, et
  le geste qui le déplace — le remettre au locataire, le rendre au bailleur. Ils ne se
  lisaient que dans la fenêtre « 🔑 Accès », qui garde le choix parmi tous les lots et
  l'historique.

  Les badges viennent de l'écran hôte, lus une fois pour tous les baux (`badgesDesBaux`) :
  ce composant ne lit rien, il agit et demande la relecture (`onChange`).
-->
<script lang="ts">
	import type { AccesBail, ClientAccesBail } from '#lib/api/index.ts';
	import { seRemet, seRend, unSeul, type BailDesBadges } from '#lib/acces-bail.ts';
	import Badge from '#lib/components/Badge.svelte';
	import { tenter } from '#lib/erreurs.ts';
	import { statutAccesBadge, statutAccesLabel } from '#lib/types-acces.ts';
	import { t } from '#lib/i18n/index.ts';

	export let bail: BailDesBadges;
	/**  `null` : pas encore lus. */
	export let acces: AccesBail[] | null;
	export let echec = false;
	/**  `null` avec `modifiable` faux : le locataire lit, il n'agit pas (#3974). */
	export let client: ClientAccesBail | null = null;
	/**  Faux : qui regarde lit sans agir (`peutConfier`, arbitrage n° 98). */
	export let modifiable: boolean;
	export let onChange: () => Promise<void> = async () => {};
	/**  Ce que dit la liste vide ; par défaut, celle du lot. */
	export let vide: string | null = null;

	let enCours = false;

	async function agir(a: AccesBail, geste: 'remettre' | 'rendre') {
		if (!client) return;
		const routes = client;
		enCours = true;
		await tenter(
			async () => {
				await routes[geste](bail.id, unSeul(a));
				await onChange();
			},
			geste === 'remettre'
				? $t('{code} remis au locataire', { code: a.code })
				: $t('{code} rendu au bailleur', { code: a.code }),
		);
		enCours = false;
	}
</script>

{#if echec}
	<p class="badges-echec">{$t('Impossible de lire les badges de ce lot.')}</p>
{:else if acces}
	<div class="badges-bail">
		<div class="badges-titre">{$t('Vigik et télécommandes')}</div>
		{#if acces.length === 0}
			<p class="text-muted-sm">
				{vide ?? $t('Aucun Vigik ni télécommande rattaché à ce lot.')}
			</p>
		{/if}
		<ul>
			{#each acces as a (a.type + a.id)}
				<li>
					<span>{a.type === 'vigik' ? $t('🏷️ Vigik') : $t('📡 Télécommande')}</span>
					<span class="texte-code">{a.code}</span>
					{#if a.chez_locataire}
						<span class="badge badge-yellow">{$t('Chez locataire')}</span>
					{:else}
						<span class="badge badge-blue">{$t('Chez bailleur')}</span>
					{/if}
					{#if a.statut !== 'actif'}
						<Badge teinte={statutAccesBadge(a.statut)}>{$t(statutAccesLabel(a.statut))}</Badge>
					{:else if a.motif_non_eligible}
						<span class="text-muted-sm">{a.motif_non_eligible}</span>
					{/if}
					{#if modifiable}
						<span class="badges-gestes">
							{#if seRemet(a, bail.id)}
								<button
									type="button"
									class="btn btn-xs btn-outline"
									disabled={enCours}
									aria-label={$t('Remettre {code} au locataire', { code: a.code })}
									on:click={() => agir(a, 'remettre')}
								>
									{$t('Remettre au locataire')}
								</button>
							{/if}
							{#if seRend(a, bail)}
								<button
									type="button"
									class="btn btn-xs btn-outline"
									disabled={enCours}
									aria-label={$t('Rendre {code} au bailleur', { code: a.code })}
									on:click={() => agir(a, 'rendre')}
								>
									{$t('Rendre au bailleur')}
								</button>
							{/if}
						</span>
					{/if}
				</li>
			{/each}
		</ul>
	</div>
{/if}

<style>
	.badges-bail {
		margin-bottom: 0.75rem;
	}
	.badges-titre {
		font-weight: 600;
		font-size: var(--fs-base);
		margin-bottom: 0.35rem;
	}
	.badges-bail ul {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.badges-bail li {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.5rem;
		padding: 0.35rem 0;
		font-size: var(--fs-md);
		border-top: 1px solid var(--color-border);
	}
	.badges-gestes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		margin-left: auto;
	}
	.badges-echec {
		font-size: var(--fs-md);
		color: var(--color-warning-texte);
		margin-bottom: 0.75rem;
	}
</style>
