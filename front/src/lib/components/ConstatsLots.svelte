<!--
  Les constats du PATRIMOINE — ceux de l'état descriptif avant son application
  (#2213) et ceux de l'onglet Lots (#2216) : un badge de gravité, le message, les
  lots qu'il cite, puis les objets sans lot (un badge, une télécommande de prestataire),
  cités par leur code — jamais sous « Lot » (#3702). Le modèle est un seul côté serveur
  (`utils/constats`), le rendu l'est ici.

  Ordre : ce qui bloque ou ne se calcule pas d'abord, puis ce qu'il faut savoir
  (`#lib/constats.ts`, table publiée aux apps, #2756). Au-delà de douze lots cités, le compte suffit à agir.

  ⚠️ À ne pas confondre avec `ListeConstats`, qui lit les lignes textuelles de
  `check-reliability.sh` (« [FAIL] … ») : autre source, autre forme.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import type { ConstatPatrimoine } from '#lib/api/index.ts';
	import { BADGE_GRAVITE, LIBELLE_GRAVITE, rangGravite } from '#lib/constats.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	export let constats: ConstatPatrimoine[] = [];
	/** Ce qu'on dit quand il n'y en a aucun ; rien = « Aucun constat. », traduit. */
	export let videTexte: string | null = null;

	const LOTS_MONTRES = 12;

	$: ordonnes = [...constats].sort((a, b) => rangGravite(a.gravite) - rangGravite(b.gravite));

	/** Les douze premiers, et le compte du reste — redéfinie quand la langue change. */
	$: cites = (liste: string[]): string => {
		const reste = liste.length - LOTS_MONTRES;
		const montres = liste.slice(0, LOTS_MONTRES).join(', ');
		return reste > 0 ? `${montres} ${$t('et {n} autre(s)', { n: reste })}` : montres;
	};

	/** « Lots 110, 112 · télécommande TC-0003 » : « Lot » ne précède que des lots. */
	$: citation = (c: ConstatPatrimoine): string => {
		const lots = c.lots.length
			? `${c.lots.length > 1 ? $t('Lots') : $t('Lot')} ${cites(c.lots)}`
			: '';
		const objets = cites(c.objets);
		return lots && objets ? `${lots}${SEPARATEUR.point}${objets}` : lots || objets;
	};
</script>

{#if ordonnes.length === 0}
	<p class="muted">{videTexte ?? $t('Aucun constat.')}</p>
{:else}
	<ul class="constats">
		<!-- Le rang dans la clé : la fiche d'une personne cite le même écart une fois par lot
		     ou par badge — même code, même message —, et une clé répétée est fatale en Svelte. -->
		{#each ordonnes as c, i (`${i}|${c.code}`)}
			<li>
				<Badge teinte={BADGE_GRAVITE[c.gravite]}>
					{$t(LIBELLE_GRAVITE[c.gravite] ?? c.gravite)}
				</Badge>
				<div>
					<p class="constat-message">{c.message}</p>
					{#if c.lots.length || c.objets.length}
						<p class="aide">{citation(c)}</p>
					{/if}
				</div>
			</li>
		{/each}
	</ul>
{/if}

<style>
	.constats {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 0.75rem;
	}
	.constats li {
		display: grid;
		grid-template-columns: auto 1fr;
		gap: 0.6rem;
		align-items: start;
	}
	.constat-message {
		margin: 0;
	}
</style>
