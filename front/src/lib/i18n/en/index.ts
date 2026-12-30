/**
 * Le catalogue anglais, réuni : un domaine par fichier, une constante chacun (#3299).
 * C'est la table que `tables-clients.json` publie aux apps (`catalogueAnglais`).
 * Contrôle : `npm run lint:catalogue` (le catalogue est exactement la réunion des domaines).
 */
import { AUTH } from './auth.ts';
import { HABILLAGE } from './habillage.ts';
import { REGLAGES } from './reglages.ts';
import { API } from './api.ts';
import { COMMUN } from './commun.ts';
import { AFFAIRES } from './affaires.ts';
import { AFFAIRES_2 } from './affaires-2.ts';
import { SYNTHESE } from './synthese.ts';
import { PUBLICATIONS } from './publications.ts';
import { FORMULAIRES } from './formulaires.ts';
import { RESIDENCE } from './residence.ts';
import { LOTS } from './lots.ts';
import { PROFIL } from './profil.ts';
import { INTERFACE } from './interface.ts';
import { INTERFACE_2 } from './interface-2.ts';
import { PRESTATAIRES } from './prestataires.ts';
import { CONSEIL } from './conseil.ts';
import { CONSEIL_REPORTING } from './conseil-reporting.ts';
import { ADMIN } from './admin.ts';
import { ADMIN_2 } from './admin-2.ts';
import { ADMIN_3 } from './admin-3.ts';
import { ADMIN_4 } from './admin-4.ts';
import { ADMIN_5 } from './admin-5.ts';
import { ADMIN_6 } from './admin-6.ts';
import { ADMIN_7 } from './admin-7.ts';
import { ADMIN_8 } from './admin-8.ts';
import { CONSEIL_2 } from './conseil-2.ts';
import { CONSEIL_FICHES } from './conseil-fiches.ts';
import { CONSEIL_MATERIEL } from './conseil-materiel.ts';
import { CONSEIL_PLAN_LOTS } from './conseil-plan-lots.ts';
import { CONSEIL_PLAN_NIVEAUX } from './conseil-plan-niveaux.ts';
import { CONSEIL_VENTES } from './conseil-ventes.ts';
import { ARRIVEE } from './arrivee.ts';
import { DEMANDES_ACCES } from './demandes-acces.ts';
import { DEPARTS } from './departs.ts';
import { LOCATAIRES } from './locataires.ts';

export const CATALOGUE_EN: Record<string, string> = {
	...HABILLAGE,
	...AUTH,
	...REGLAGES,
	...API,
	...COMMUN,
	...AFFAIRES,
	...AFFAIRES_2,
	...SYNTHESE,
	...PUBLICATIONS,
	...FORMULAIRES,
	...RESIDENCE,
	...LOTS,
	...PROFIL,
	...INTERFACE,
	...INTERFACE_2,
	...PRESTATAIRES,
	...CONSEIL,
	...CONSEIL_REPORTING,
	...ADMIN,
	...ADMIN_2,
	...ADMIN_3,
	...ADMIN_4,
	...ADMIN_5,
	...ADMIN_6,
	...ADMIN_7,
	...ADMIN_8,
	...CONSEIL_2,
	...CONSEIL_FICHES,
	...CONSEIL_MATERIEL,
	...CONSEIL_PLAN_LOTS,
	...CONSEIL_PLAN_NIVEAUX,
	...CONSEIL_VENTES,
	...ARRIVEE,
	...DEMANDES_ACCES,
	...DEPARTS,
	...LOCATAIRES,
};
