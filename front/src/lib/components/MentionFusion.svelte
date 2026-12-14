<!--
  MentionFusion.svelte — « 🔀 Fusionnée dans TK-… » : où se poursuit le suivi (#1704).

  Une affaire absorbée à la clôture d'une autre n'a plus de fil à elle : ses
  suites ont rejoint la principale, et le serveur lui refuse toute Suite
  (`refuser_si_absorbee`). Cette mention prend la place du bouton « Ajouter une
  suite » et dit où aller.

  Le numéro n'est donné qu'à qui LIT la principale (`fusionnee_dans`, rendu par
  le serveur) ; aux autres, le fait seul — un lien ne révèle rien.
-->
<script lang="ts">
	import type { Ticket } from '#lib/api/index.ts';
	import { lienTicket } from '#lib/tickets.ts';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let ticket: Pick<Ticket, 'fusionnee' | 'fusionnee_dans'>;
</script>

{#if ticket.fusionnee}
	<p class="aide mention-fusion">
		🔀 {#if ticket.fusionnee_dans}
			<PhraseBalisee
				phrase={$t('Fusionnée dans {affaire} : son suivi se poursuit là-bas.')}
				liens={{
					affaire: {
						href: lienTicket(ticket.fusionnee_dans.id),
						texte: ticket.fusionnee_dans.numero,
					},
				}}
			/>
		{:else}
			{$t('Fusionnée dans une autre affaire, où son suivi se poursuit.')}
		{/if}
	</p>
{/if}

<style>
	.mention-fusion {
		margin: 0;
	}
</style>
