<!--
  Après une réinitialisation du mot de passe : garder ou retirer chaque passkey et chaque compte
  lié. La connexion mène ici (`#lib/entree`) tant que la question n'a pas de réponse ; « Plus tard »
  laisse entrer, et la question revient à la connexion suivante.
-->
<script lang="ts">
	import PassageOblige from '#lib/components/PassageOblige.svelte';
	import RevueMoyensDEntree from '#lib/components/RevueMoyensDEntree.svelte';
	import { t } from '#lib/i18n/index.ts';
</script>

<PassageOblige
	titre={$t('Ce qui ouvre votre compte')}
	doitPasser={(moi) => !!moi.moyens_a_revoir}
	remettable
	let:entrer
>
	<RevueMoyensDEntree {entrer} />
</PassageOblige>
