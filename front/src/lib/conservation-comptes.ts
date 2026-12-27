/**
 * Les durées de conservation d'un compte, telles que l'inscription les annonce (#3303).
 *
 * Elles sont celles de la purge (`api/app/utils/purge_comptes/regles.py`), sous les mêmes
 * noms. L'écran annonçait « Durée de résidence + 3 ans », qu'aucun code n'appliquait. Front
 * et API ne partagent aucun fichier : `api/tests/test_inscription_information_rgpd.py`
 * compare cette copie au serveur, et refuse un nombre écrit dans l'écran.
 */
export const INACTIVITE_ANS = 2;
export const DELAI_AVANT_SUPPRESSION_JOURS = 30;
export const DELAI_REFUS_JOURS = 30;
export const DELAI_ATTENTE_MOIS = 6;
