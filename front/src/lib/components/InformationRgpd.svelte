<!--
  L'information RGPD de l'inscription (art. 13) — sortie de l'écran le 26/12/2026 (#3303).

  Texte JURIDIQUE : il reste en français, qui fait foi, et `lang="fr"` le dit au lecteur
  d'écran et à `lint:catalogue` (#3291, décision 3).

  🔴 Rien n'y est affirmé de mémoire : le responsable se lit dans la politique servie
  (`responsable-traitement`), les durées sont celles de la purge (`conservation-comptes`).
  Si la politique n'arrive pas, le texte y renvoie au lieu de nommer quelqu'un.

  Information par niveaux : le responsable, les finalités et les droits se lisent sans geste
  (l'opposition à part, art. 21-4) ; la base légale et la conservation sont sous « Voir le détail ».
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import VoletTexte from '#lib/components/VoletTexte.svelte';
	import { config as configApi } from '#lib/api/index.ts';
	import { essayer } from '#lib/chargement.ts';
	import {
		DELAI_ATTENTE_MOIS,
		DELAI_AVANT_SUPPRESSION_JOURS,
		DELAI_REFUS_JOURS,
		INACTIVITE_ANS,
	} from '#lib/conservation-comptes.ts';
	import { responsableSelonLaPolitique } from '#lib/responsable-traitement.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';

	let responsable: string | null = null;
	/** Le paragraphe servi commence déjà par ces mots : l'intitulé les répéterait. */
	$: annonce = /^le responsable du traitement/i.test(responsable ?? '');
	onMount(async () => {
		const [politique] = await essayer(
			configApi.texteLegal('politique_confidentialite', 'fr'),
			null,
		);
		if (politique) responsable = responsableSelonLaPolitique(politique.html);
	});
</script>

<div class="rgpd-info" lang="fr">
	<p>
		{#if !annonce}<strong>Responsable du traitement :</strong>&nbsp;{/if}{responsable ??
			'son nom et son adresse sont au point 1 de la politique de confidentialité.'}<br />
		<strong>Finalités :</strong> gestion de la copropriété, échanges entre les résidents et avec le conseil
		syndical, sécurité du site, mesure de son audience.
	</p>
	<p>
		<strong>Droit d’opposition :</strong> vous pouvez à tout moment vous opposer aux traitements fondés
		sur l’intérêt légitime, pour une raison tenant à votre situation particulière ; la politique dit comment.
		La mesure d’audience se refuse depuis votre profil, sans raison à donner.
	</p>
	<p>
		<strong>Vos autres droits :</strong> accès, rectification, effacement, limitation, portabilité, retrait
		du consentement, réclamation auprès de la CNIL. La politique dit comment les exercer, et qui lit vos
		données.
	</p>
	<VoletTexte titre="Voir le détail">
		<p>
			<strong>Base légale :</strong> intérêt légitime (art. 6-1-f du RGPD), détaillé dans la politique
			; votre consentement, seulement pour publier votre avis sur l’application.
		</p>
		<p>
			<strong>Conservation :</strong> un compte resté {INACTIVITE_ANS} ans sans connexion reçoit un avertissement
			par courriel, puis il est supprimé {DELAI_AVANT_SUPPRESSION_JOURS} jours plus tard s’il ne s’est
			pas reconnecté. Une inscription restée sans réponse est supprimée {DELAI_ATTENTE_MOIS} mois après
			la demande, un compte refusé {DELAI_REFUS_JOURS} jours après le refus. Vos contributions à la vie
			commune restent à la copropriété, votre nom d’auteur remplacé par « Ancien résident ». Ce que chacun
			a écrit n’est pas modifié : votre nom peut y rester, la politique donne des exemples. Vos petites
			annonces et votre avis sur l’application sont supprimés.
		</p>
	</VoletTexte>
	<p>
		<a href="/politique-de-confidentialite" target="_blank" rel="noopener">
			Voir la politique complète
		</a>{SEPARATEUR.point}<a href="/mentions-legales" target="_blank" rel="noopener">
			Mentions légales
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
