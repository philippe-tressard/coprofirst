<!--
  **Qui a remis ou repris les badges d'un bail, et quand** (#3934).

  Le conseil confie les badges du lot tant qu'aucun copropriétaire n'y est inscrit ;
  le copropriétaire, ensuite, en décide seul. « Il serait bon d'indiquer qui fait quoi
  pour ne pas perdre l'historique » : chaque remise et chaque retour est servi avec son
  auteur (`remise_acces`), et se lit ici, plié, sous la liste des badges — dans la modale
  du bailleur comme dans celle du conseil.

  Chargé au premier dépliage : la modale s'ouvre pour agir, pas pour relire.
-->
<script lang="ts">
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import type { RemiseAcces } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { fmtDatetime } from '#lib/date.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  Lit l'historique du bail — la route du bailleur ou celle du conseil. */
	export let charger: () => Promise<RemiseAcces[]>;

	let ouvert = false;
	let lignes: RemiseAcces[] | null = null;
	let chargement = false;
	let erreur = '';

	async function lire() {
		chargement = true;
		erreur = '';
		try {
			lignes = await charger();
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	}

	/**  L'appelant décide de l'ouverture (`surBascule`) : le premier dépliage lit. */
	function basculer() {
		ouvert = !ouvert;
		if (ouvert && lignes === null && !chargement) void lire();
	}
</script>

<SectionRepliee
	titre={$t('📁 Historique des badges')}
	compte={lignes?.length ?? null}
	{ouvert}
	surBascule={basculer}
>
	<EtatListe
		{chargement}
		{erreur}
		vide={lignes?.length === 0}
		titreVide={$t('Aucun badge remis ni repris pour ce bail.')}
	>
		<ul class="liste-bordee">
			{#each lignes ?? [] as l, i (i)}
				<li class="ligne-remise">
					<span class="texte-code">{l.code}</span>
					{SEPARATEUR.tiret}{l.geste === 'remis'
						? $t('remis au locataire par {auteur}', { auteur: l.auteur ?? '—' })
						: l.auteur
							? $t('repris par {auteur}', { auteur: l.auteur })
							: $t('rendu à la fin du bail')}
					<span class="text-muted-sm">{SEPARATEUR.point}{fmtDatetime(l.le)}</span>
				</li>
			{/each}
		</ul>
	</EtatListe>
</SectionRepliee>

<style>
	.ligne-remise {
		padding: 0.4rem 0.6rem;
		font-size: var(--fs-md);
	}
</style>
