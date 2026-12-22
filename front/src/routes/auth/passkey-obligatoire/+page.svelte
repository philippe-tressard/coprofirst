<!--
  L'administrateur inscrit après le lot 1b enregistre sa passkey avant d'entrer (#3775).

  Arbitré le 20/12/2026 : un compte créé après la livraison qui porte le rôle Admin
  présente sa passkey à chaque connexion. Tant qu'il n'en a aucune, l'API ne lui ouvre que
  son profil et l'enregistrement (`api/app/auth/passkey_admin.py`) ; la connexion et le
  squelette `(app)` mènent ici (`#lib/passkey-obligatoire`). L'ajout est celui du Profil
  (`MesPasskeys`), qui porte aussi la consigne ; une seconde passkey s'ajoute ensuite au Profil.
-->
<script lang="ts">
	import PassageOblige from '#lib/components/PassageOblige.svelte';
	import MesPasskeys from '#lib/components/MesPasskeys.svelte';
	import { t } from '#lib/i18n/index.ts';
</script>

<PassageOblige
	titre={$t('Enregistrer votre passkey')}
	doitPasser={(moi) => !!moi.passkey_a_enregistrer}
	let:entrer
>
	<MesPasskeys exigee apresAjout={entrer} />
</PassageOblige>
