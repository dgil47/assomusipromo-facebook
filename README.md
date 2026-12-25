# AssoMusiPromo Facebook

Application Mistral Studio destinée à préparer une publication Facebook hebdomadaire pour AssoMusiPromo, école de musique associative à Pornichet.

## Règles éditoriales

- Ne jamais afficher les tarifs des cours, de l’adhésion ou des inscriptions.
- S’appuyer sur le site AssoMusiPromo, les actualités fournies par l’association et l’agenda artistique officiel de la Ville de Pornichet.
- Exclure explicitement la page `tarifs-et-inscriptions` des sources collectées.
- Distinguer clairement les événements extérieurs des actions organisées par AssoMusiPromo.
- Ne rien publier sur Facebook sans validation humaine explicite.

## Composants

Le projet Mistral Apps se trouve dans `assomusipromo/` :

- `apps/web` : tableau de bord français pour saisir les actualités et relire les brouillons ;
- `apps/api` : API authentifiée par la passerelle Studio ;
- `apps/worker` : workflows durables de préparation et de publication ;
- `packages/py/db` : modèles SQLModel et migration Postgres.

Les workflows sont :

- `assomusipromo_prepare_draft` : collecte les six sources autorisées, appelle `mistral-small-2603`, valide le résultat et enregistre le brouillon ;
- `assomusipromo_publish_draft` : simule sans effet ou publie après approbation, avec réconciliation si l’issue d’une publication précédente est incertaine.

Les photos sont des URLs HTTPS fournies dans les actualités. Leur utilisation suppose que l’association détient les droits nécessaires.

## Vérifications locales

```bash
cd assomusipromo
bun run install-all
bun run check
bun run test
bunx nx run worker:semgrep
```

Les tests du worker utilisent un vrai worker Temporal en processus. Les appels aux sites, à Mistral et à Facebook sont simulés dans les tests unitaires ; la collecte des six sources publiques a également été vérifiée séparément.

## Configuration

Les noms de variables sont déclarés dans `assomusipromo/.env.example`. Ne jamais committer `.env` ni aucune valeur secrète.

- `EDITORIAL_MODEL` : `mistral-small-2603` par défaut ;
- `FACEBOOK_PAGE_ID` : identifiant de la page Facebook ;
- `FACEBOOK_PAGE_ACCESS_TOKEN` : jeton de page avec `pages_manage_posts`, à stocker comme secret workspace dans Studio ;
- `FACEBOOK_GRAPH_API_BASE_URL` : `https://graph.facebook.com/v27.0` par défaut.

Le jeton Facebook est transmis dans l’en-tête `Authorization`, jamais dans une URL, un prompt, un log ou le dépôt GitHub.

## Déploiement et planification

Après revue et approbation explicite, committer et pousser la branche puis lancer `mistral deploy` depuis `assomusipromo/`. Configurer les secrets avant tout essai de publication réelle.

Ne créer la planification qu’après un essai concluant :

- workflow : `assomusipromo_prepare_draft` ;
- fréquence : chaque mardi à 10 h 00 ;
- fuseau : `Europe/Paris` ;
- chevauchement : `skip` ;
- rattrapage : 24 heures ;
- pause en cas d’échec : activée.

Le bouton « Simuler » ne publie rien. Le bouton « Approuver et publier » est la seule action qui déclenche une publication Facebook réelle.
