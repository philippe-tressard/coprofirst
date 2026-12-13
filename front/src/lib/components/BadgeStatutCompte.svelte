<!--
  Le badge du STATUT d'un compte (copropriétaire, locataire…), sa teinte et son libellé
  abrégé traduit (`#lib/roles` : `badgeStatut`, `libelleStatutAbrege`) — écrit une fois
  pour la liste des utilisateurs et celle des comptes à valider (#3334). Sans statut :
  un tiret.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { badgeStatut, libelleStatutAbrege } from '#lib/roles.ts';

	export let statut: string | null | undefined;
</script>

<Badge teinte={badgeStatut(statut)}>{statut ? libelleStatutAbrege(statut, $t) : '—'}</Badge>
