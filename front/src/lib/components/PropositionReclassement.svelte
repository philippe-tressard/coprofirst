<!--
  La PROPOSITION DE RECLASSEMENT d'un dossier Bug (#3733, spec §6) — à son auteur seul.

  L'éditeur juge que le dossier ne parle pas du site mais de la copropriété, et propose
  une catégorie ; l'auteur décide d'un clic. Ce qui change est la LECTURE : reclassé, le
  dossier et tout son fil se lisent comme les autres dossiers de la catégorie — d'où la
  pastille de qui lira, servie avec la proposition, et la confirmation. Garder privé
  clôt le dossier (décision de Philippe du 20/12/2026).

  La règle et le droit vivent au serveur (`utils/remontees_bug/reclassement`) ; l'encart
  n'est servi qu'à l'auteur, et la route refuse un second clic.
-->
<script lang="ts">
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { reclassement, type PropositionReclassement, type Ticket } from '#lib/api/index.ts';
	import { confirmer } from '#lib/confirmation.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let ticketId: number;
	export let proposition: PropositionReclassement;
	/** Le dossier rendu par la décision : la page le remet en place. */
	export let decide: (ticket: Ticket) => void;

	let envoi = false;

	async function decider(accepter: boolean) {
		const categorie = proposition.libelle;
		const oui = await confirmer(
			accepter
				? {
						titre: $t('Reclasser ce dossier'),
						message: $t(
							'Il passera en « {categorie} » et sera lu comme les autres dossiers de cette catégorie, avec tout son fil : {qui}.',
							{ categorie, qui: proposition.lecture.titre },
						),
						libelleConfirmer: $t('Reclasser'),
					}
				: {
						titre: $t('Garder ce dossier privé'),
						message: $t(
							'Il restera lu du seul gestionnaire du site, et il sera clos. Pour une demande à la copropriété, vous ouvrirez un nouveau dossier.',
						),
						libelleConfirmer: $t('Garder privé'),
					},
		);
		if (!oui) return;
		envoi = true;
		try {
			decide(await reclassement.decider(ticketId, accepter));
		} catch (err) {
			toast('error', messageErreur(err));
		} finally {
			envoi = false;
		}
	}
</script>

<div class="proposition-reclassement">
	<EncartAvertissement role="note">
		<p>
			{$t(
				'L’éditeur propose de reclasser ce dossier en « {categorie} » : il ne semble pas concerner le site, mais la copropriété.',
				{ categorie: proposition.libelle },
			)}
		</p>
		<p>
			<PhraseBalisee
				phrase={$t('Reclassé, il sera lu par : {qui}.')}
				gras={{ qui: proposition.lecture.titre }}
			/>
		</p>
		<div class="actions">
			<button
				class="btn btn-outline"
				type="button"
				disabled={envoi}
				on:click={() => decider(false)}
			>
				{$t('Garder privé')}
			</button>
			<button class="btn btn-primary" type="button" disabled={envoi} on:click={() => decider(true)}>
				{$t('Reclasser en « {categorie} »', { categorie: proposition.libelle })}
			</button>
		</div>
	</EncartAvertissement>
</div>

<style>
	.proposition-reclassement {
		margin-bottom: 1rem;
	}
	.proposition-reclassement p {
		margin: 0 0 0.5rem;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		gap: 0.5rem;
	}
</style>
