<!--
  Les sous-lignes d'une tâche planifiée, une par nœud qui en a rendu compte, sous sa
  ligne de synthèse dans « Tâches planifiées » (Admin › Maintenance).

  Extrait de `TachesPlanifiees` le 14/12/2026 (#3499) : l'écran était à 499 lignes, et
  sa phrase coupée ne pouvait se recomposer sans le faire déborder. La notion se détache
  d'elle-même : la synthèse dit le dernier rapport, ces lignes disent chaque nœud.

  UNE SOUS-LIGNE PAR NŒUD, toujours visible (#331).
  C'est elle, et non l'état de synthèse, qui garantit qu'un nœud sain ne compense pas un
  nœud muet. Toujours visible et non dépliable : ce qu'il faut voir sans cliquer ne se
  range pas derrière un clic.

  🔴 RENDUE MÊME POUR UN SEUL NŒUD depuis le 20/08/2026, demandé à l'écran :
  *« Uniformise le visuel à toutes les tâches »*. La règle d'avant — « au-delà d'un nœud,
  sinon c'est du bruit » — reposait sur une idée juste et une conclusion fausse.

  Juste : une sous-ligne unique répète la synthèse. Fausse : elle n'en est pas moins une
  INFORMATION, et c'est même la plus utile du tableau. « Sauvegarde quotidienne · RPI2 »
  seul ne dit pas « tout va bien sur rpi2 » — il dit *« rpi1 n'a JAMAIS rendu compte de
  cette tâche »*. Le masquer faisait disparaître le seul indice d'un nœud qui ne parle
  pas, exactement ce que #331 voulait empêcher.

  ⚠️ Et l'écran ne peut pas encore dire quels nœuds étaient ATTENDUS : rien ne le déclare.
  Un nœud qui n'a jamais écrit reste donc absent du tableau plutôt qu'affiché en creux.
  C'est #488, et c'est ce qui reste à faire.
-->
<script lang="ts">
	import type { SanteTacheNoeud } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import { fmtDatetime } from '#lib/date.ts';
	import { CLASSE_STATUT, aideStatutTache, libelleStatutTache } from '#lib/taches.ts';
	import { t } from '#lib/i18n/index.ts';

	export let noeuds: SanteTacheNoeud[] = [];
</script>

{#each noeuds as n (n.noeud)}
	<tr class="par-noeud">
		<td></td>
		<td class="muted">↳ {n.noeud.toUpperCase()}</td>
		<td>
			<Badge teinte={CLASSE_STATUT[n.statut] ?? 'badge-red'} title={aideStatutTache(n.statut, $t)}>
				{libelleStatutTache(n.statut, $t)}
			</Badge>
		</td>
		<td class="muted">{n.derniere ? fmtDatetime(n.derniere) : '—'}</td>
	</tr>
{/each}

<style>
	/*  Sous-ligne par nœud : rattachée visuellement à sa tâche sans devenir une
	    ligne de plein droit, sinon on relit un tableau à double granularité —
	    exactement ce qui avait été corrigé le 11/08/2026. */
	tr.par-noeud > td {
		padding-top: 0.15rem;
		padding-bottom: 0.15rem;
		font-size: 0.95em;
	}
</style>
