<!--
  Le pavé **RGPD** du profil : les droits du résident, et le réglage de
  télémétrie qui les met en pratique.

  Extrait de `routes/(app)/profil/+page.svelte` le 22/09/2026, au fil de l'eau :
  la page faisait 619 lignes et le garde-fou de modularité (rang 1) a refusé
  qu'elle grossisse en recevant la mention « réglage par défaut » (#1147).

  🔴 Ce bloc, et pas un autre : il ne partage **aucun état** avec le reste de la
  page — ni chargement, ni enregistrement, ni message. Il se lit seul, donc il
  se déplace seul. Les trois cartes qui restent (identité, résidence, lots)
  partagent toutes `user`, `saving` et les mêmes gestes de sauvegarde : les
  sortir demanderait de remonter cet état, c'est-à-dire d'en faire une notion de
  plus plutôt qu'une de moins.

  ⚠️ La carte porte ses couleurs en ligne, comme avant l'extraction. Elles ne
  sont PAS de la charte (un ambre qui n'existe nulle part ailleurs) — c'est une
  dérive à traiter avec les 206 couleurs en dur déjà relevées (#1055), pas au
  détour d'un déplacement de fichier qui la ferait passer pour une décision.
-->
<script lang="ts">
	import TelemetrieRGPD from '#lib/components/TelemetrieRGPD.svelte';
	import SuppressionCompte from '#lib/components/SuppressionCompte.svelte';
	import { t } from '#lib/i18n/index.ts';
</script>

<!-- ── RGPD ─────────────────────────────────────────────────────────────── -->
<section class="card carte-droits">
	<h2 class="titre-droits">{$t('Vos droits (RGPD)')}</h2>
	<!--  L’information sur les droits est un texte JURIDIQUE : elle reste en français, qui fait
	      foi, jusqu’à la traduction relue (#3291, décision 3 ; lot 8, #3303),
	      comme l’information RGPD de l’inscription. `lang="fr"` le dit au lecteur d’écran et à
	      `lint:catalogue`. -->
	<p class="texte-droits" lang="fr">
		Conformément au RGPD, vous pouvez exercer vos droits d'accès, de rectification, d'effacement, de
		limitation et d'opposition, et votre droit à la portabilité des données traitées avec votre
		consentement, en écrivant au responsable du traitement à l'adresse indiquée dans la
		<a href="/politique-de-confidentialite" class="lien-politique">politique de confidentialité</a>.
		Votre accord pour publier un avis se retire à tout moment depuis l'onglet Avis. En cas de
		litige, vous pouvez saisir la CNIL.
	</p>

	<TelemetrieRGPD />

	<!-- La suppression du compte se DEMANDE ici aussi (#2699), en plus de la voie écrite. -->
	<SuppressionCompte />
</section>

<style>
	.carte-droits {
		border-color: var(--color-warning-bordure);
		background: var(--color-warning-fond);
	}
	.titre-droits {
		font-size: var(--fs-lg);
		font-weight: 600;
		margin-bottom: 0.5rem;
	}
	.texte-droits {
		font-size: var(--fs-sm);
		line-height: 1.55;
		color: var(--color-text-muted);
	}
	.lien-politique {
		color: var(--color-primary);
	}
</style>
