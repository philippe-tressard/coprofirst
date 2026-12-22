<!--
  Le mot de passe TEMPORAIRE se change avant d'entrer (#3019).

  Les deux comptes initiaux d'une installation neuve naissent avec un mot de passe
  écrit au journal du conteneur : l'API ne leur ouvre que leur profil et le
  changement (`api/app/auth/mot_de_passe_a_changer.py`). La connexion et le
  squelette `(app)` mènent ici (`#lib/mot-de-passe-temporaire`) ; le squelette de
  l'écran est celui de tout passage obligé (`PassageOblige`).
-->
<script lang="ts">
	import PassageOblige from '#lib/components/PassageOblige.svelte';
	import ChangementMotDePasse from '#lib/components/ChangementMotDePasse.svelte';
	import { t } from '#lib/i18n/index.ts';
</script>

<PassageOblige
	titre={$t('Choisir votre mot de passe')}
	doitPasser={(moi) => !!moi.mot_de_passe_a_changer}
	let:entrer
>
	<p class="auth-consigne">
		{$t(
			'Le mot de passe avec lequel vous venez de vous connecter est temporaire. Saisissez-le, puis choisissez le vôtre pour accéder à votre espace.',
		)}
	</p>
	<ChangementMotDePasse integre apresChangement={entrer} />
</PassageOblige>
