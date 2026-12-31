<!--
  Espace CS › Courriels dossiers — ce que la relève a fait de chaque message reçu à
  l'adresse des affaires, et pourquoi (#1447, ouvert au conseil le 05/10/2026).

  🔴 Un transfert du conseil a été refusé parce que son objet portait `TK-E000066`
  pour `TK-E00066`. Le refus était juste, sa trace n'était lisible que de
  l'administrateur (Paramétrage › SMTP), et la notification — « Transfert non
  versé » — renvoyait vers la liste des affaires. Le journal est ici, à la
  portée de ceux qui transfèrent, avec une pliure par message.

  Jamais le texte du message : il est dans l'affaire ou dans la boîte de
  réception. L'adresse de l'expéditeur n'est lue en entier que par
  l'administrateur — le serveur ne l'envoie pas au conseil.

  La recherche et le filtre partent au SERVEUR (#4428) : l'écran ne reçoit que les
  derniers messages, et ne sait donc pas chercher dans les autres.
-->
<script lang="ts">
	import { onDestroy } from 'svelte';
	import { courriels, type CourrielAClasser, type CourrielReleve } from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import ClasserCourriel from '#lib/components/ClasserCourriel.svelte';
	import { fmtDatetimeShort } from '#lib/date.ts';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import JournalVerdicts, { type EntreeJournal } from '#lib/components/JournalVerdicts.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { CLASSES_RELEVE, VERDICTS_RELEVE } from '#lib/courriels-affaires.ts';
	import type { TonVerdict } from '#lib/journal-verdicts.ts';
	import { listeFiltree } from '#lib/liste-filtree.ts';
	import { lienTicket } from '#lib/tickets.ts';
	import { t } from '#lib/i18n/index.ts';

	function verdictDe(r: CourrielReleve): { libelle: string; ton: TonVerdict } {
		const statut = r.a_classer?.statut;
		if (statut && statut !== 'a_classer') return CLASSES_RELEVE[statut];
		return VERDICTS_RELEVE[r.decision] ?? { libelle: r.decision, ton: 'neutre' };
	}

	/**  Les messages qui attendent un geste, par ligne du journal. */
	$: enAttente = new Map(
		releves
			.filter((r) => r.a_classer?.statut === 'a_classer')
			.map((r) => [r.id, r.a_classer as CourrielAClasser]),
	);

	let recherche = '';
	let verdict = '';
	/**  Les verdicts qui se filtrent, ce qui attend un geste d'abord. Un message classé suit
	 *   l'issue qu'on lui a donnée (`courriel_recherche`, côté serveur). */
	const FILTRES = ['a_classer', 'accepte', 'relance', 'refuse', 'ignore'] as const;

	const journal = listeFiltree(courriels.journal, () => $t('Chargement impossible'));
	$: journal.demander({ q: recherche, verdict });
	onDestroy(journal.annuler);

	$: releves = $journal.recu?.messages ?? [];
	$: limite = $journal.recu?.limite ?? 0;
	$: cherche = !!(recherche.trim() || verdict);

	$: entrees = releves.map((r): EntreeJournal => ({
		cle: r.id,
		titre: r.objet || $t('(sans objet)'),
		sousTitre: r.envoye_le
			? $t('{expediteur} · envoyé le {date}', {
					expediteur: r.expediteur,
					date: fmtDatetimeShort(r.envoye_le),
				})
			: r.expediteur,
		//  Le verdict vient d'une table publiée, restée en français : traduit au rendu (#3301).
		verdict: $t(verdictDe(r).libelle),
		ton: verdictDe(r).ton,
		date: r.releve_le,
		texte: r.motif,
		lien: r.ticket_id
			? {
					href: lienTicket(r.ticket_id),
					libelle: $t('Dossier #{numero}', { numero: r.affaire ?? '' }),
				}
			: undefined,
	}));
</script>

<ReglagesListe>
	<ChampRecherche
		id="recherche-courriels"
		bind:valeur={recherche}
		placeholder={$t('Un mot, un nom, un n° de dossier…')}
		dans={$t('objet, expéditeur, n° de dossier et motif, sur 90 jours')}
	/>
	<ChoixPastilles
		options={FILTRES.map((v) => ({ val: v, label: $t(VERDICTS_RELEVE[v].libelle) }))}
		bind:valeur={verdict}
		compte={entrees.length}
		libelle={$t('Suivi')}
		libelleDevant
	/>
</ReglagesListe>

{#if $journal.chargement || $journal.erreur}
	<EtatListe chargement={$journal.chargement} erreur={$journal.erreur} compact />
{:else}
	<p class="aide largeur-saisie">
		<PhraseBalisee
			phrase={$t(
				"Les derniers messages reçus à l'adresse des dossiers, du plus récent au plus ancien, et tous ceux qui restent à classer. Un message refusé n'est pas perdu : corrigez ce que le motif indique (le plus souvent le numéro de dossier dans l'objet), puis transférez-le de nouveau. Un message {aClasser} vient d'un correspondant connu sans désigner de dossier : ouvrez-le pour le rattacher à un dossier, en créer un ou l'écarter.",
			)}
			gras={{ aClasser: $t('à classer') }}
		/>
	</p>
	{#if cherche && entrees.length >= limite}
		<p class="aide largeur-saisie" role="status">
			{$t('Seuls les {limite} plus récents s’affichent : précisez la recherche.', { limite })}
		</p>
	{/if}
	<JournalVerdicts
		{entrees}
		pliable
		recharger={journal.recharger}
		vide={cherche ? $t('Aucun message ne correspond.') : $t('Aucun message relevé pour l’instant.')}
		libelleRecharger={$t('Rafraîchir la liste des courriels')}
	>
		<svelte:fragment slot="gestes" let:cle>
			{@const message = enAttente.get(cle)}
			{#if message}
				<ClasserCourriel {message} on:classe={journal.recharger} />
			{/if}
		</svelte:fragment>
	</JournalVerdicts>
{/if}
