<!--
  L'information RGPD de l'inscription (art. 13) — sortie de l'écran le 26/12/2026 (#3303).

  Texte JURIDIQUE : le français, qui fait foi, et sa traduction sont acceptés au mot près
  (#4203). Retoucher l'un demande un nouvel accord ; la clé change alors, et `lint:catalogue`
  refuse la phrase sans sa traduction.

  🔴 Rien n'y est affirmé de mémoire : le responsable se lit dans la politique servie
  (`responsable-traitement`), les durées sont celles de la purge (`conservation-comptes`).
  Si la politique n'arrive pas, le texte y renvoie au lieu de nommer quelqu'un. Une copropriété
  qui a réécrit la sienne la garde en français : son paragraphe le dit par `lang`.

  Information par niveaux : le responsable, les finalités et les droits se lisent sans geste
  (l'opposition à part, art. 21-4) ; la base légale et la conservation sont sous « Voir le détail ».
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import AvisTraduction from '#lib/components/AvisTraduction.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import VoletTexte from '#lib/components/VoletTexte.svelte';
	import { config as configApi } from '#lib/api/index.ts';
	import { essayer } from '#lib/chargement.ts';
	import {
		DELAI_ATTENTE_MOIS,
		DELAI_AVANT_SUPPRESSION_JOURS,
		DELAI_REFUS_JOURS,
		INACTIVITE_ANS,
	} from '#lib/conservation-comptes.ts';
	import { langue, t, type Langue } from '#lib/i18n/index.ts';
	import { responsableSelonLaPolitique } from '#lib/responsable-traitement.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	let responsable: string | null = null;
	let langueServie = '';
	/** Le paragraphe servi commence déjà par ces mots : l'intitulé les répéterait — sauf si le
	 *  paragraphe est resté dans une autre langue que l'écran. */
	$: annonce =
		langueServie === $langue &&
		/^(le responsable du traitement|the data controller)/i.test(responsable ?? '');
	/** Relue quand la langue change : sans réponse du serveur, elle ne se pose qu'après le montage. */
	async function lirePolitique(voulue: Langue) {
		const [politique] = await essayer(
			configApi.texteLegal('politique_confidentialite', voulue),
			null,
		);
		if (!politique || voulue !== $langue) return;
		responsable = responsableSelonLaPolitique(politique.html);
		langueServie = politique.langue;
	}
	onMount(() => langue.subscribe(lirePolitique));
</script>

<div class="rgpd-info">
	<p>
		{#if responsable}
			{#if !annonce}<strong>{$t('Responsable du traitement :')}</strong>&nbsp;{/if}<span
				lang={langueServie}
			>
				{responsable}
			</span>
		{:else}
			<PhraseBalisee
				phrase={$t(
					'{libelle} son nom et son adresse sont au point 1 de la politique de confidentialité.',
				)}
				gras={{ libelle: $t('Responsable du traitement :') }}
			/>
		{/if}
		<br />
		<PhraseBalisee
			phrase={$t(
				'{libelle} gestion de la copropriété, échanges entre les résidents et avec le conseil syndical, sécurité du site, mesure de son audience.',
			)}
			gras={{ libelle: $t('Finalité :') }}
		/>
	</p>
	<p>
		<PhraseBalisee
			phrase={$t(
				'{libelle} vous pouvez à tout moment vous opposer aux traitements fondés sur l’intérêt légitime, pour une raison tenant à votre situation particulière ; la politique dit comment. Le rattachement de la mesure d’audience à votre compte se refuse depuis votre profil, sans raison à donner.',
			)}
			gras={{ libelle: $t('Droit d’opposition :') }}
		/>
	</p>
	<p>
		<PhraseBalisee
			phrase={$t(
				'{libelle} accès, rectification, effacement, limitation, portabilité, retrait du consentement, réclamation auprès de la CNIL. La politique dit comment les exercer, et qui lit vos données.',
			)}
			gras={{ libelle: $t('Vos autres droits :') }}
		/>
	</p>
	<VoletTexte titre={$t('Voir le détail')}>
		<p>
			<PhraseBalisee
				phrase={$t(
					'{libelle} intérêt légitime (art. 6-1-f du RGPD), détaillé dans la politique ; votre consentement, seulement pour publier votre avis sur l’application et pour rattacher la mesure d’audience à votre compte.',
				)}
				gras={{ libelle: $t('Base légale :') }}
			/>
		</p>
		<p>
			<PhraseBalisee
				phrase={$t(
					'{libelle} un compte resté {inactivite} ans sans connexion reçoit un avertissement par courriel, puis il est supprimé {preavis} jours plus tard s’il ne s’est pas reconnecté. Une inscription restée sans réponse est supprimée {attente} mois après la demande, un compte refusé {refus} jours après le refus. Vos contributions à la vie commune restent à la copropriété, votre nom d’auteur remplacé par « Ancien résident ». Ce que chacun a écrit n’est pas modifié : votre nom peut y rester, la politique donne des exemples. Vos petites annonces et votre avis sur l’application sont supprimés.',
					{
						inactivite: INACTIVITE_ANS,
						preavis: DELAI_AVANT_SUPPRESSION_JOURS,
						attente: DELAI_ATTENTE_MOIS,
						refus: DELAI_REFUS_JOURS,
					},
				)}
				gras={{ libelle: $t('Conservation :') }}
			/>
		</p>
	</VoletTexte>
	<AvisTraduction />
	<p>
		<a href="/politique-de-confidentialite" target="_blank" rel="noopener">
			{$t('Voir la politique complète')}
		</a>{SEPARATEUR.point}<a href="/mentions-legales" target="_blank" rel="noopener">
			{$t('Mentions légales')}
		</a>
	</p>
</div>

<style>
	.rgpd-info {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin-bottom: 0.5rem;
		line-height: 1.5;
	}
	.rgpd-info p {
		margin: 0 0 0.5rem;
	}
</style>
