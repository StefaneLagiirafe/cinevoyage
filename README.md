# CinéVoyage : prototype

Site statique qui associe des films, séries et romans cultes à leurs lieux réels, et à des moyens de s'y rendre (visites, circuits, séjours). Il se met à jour automatiquement chaque semaine.

> **Prototype.** Les 12 œuvres et les 41 lieux de `data/catalogue.yaml` sont des données de démonstration, avec des coordonnées approximatives. Il faut les vérifier avant toute mise en ligne publique.

## Fonctionnement

| Étape | Fichier | Automatique ? |
| --- | --- | --- |
| Liste des œuvres suivies, lieux vérifiés, offres officielles | `data/catalogue.yaml` | Non : saisi à la main, ou par Claude lors d'un passage programmé |
| Lieux de tournage (P915) et lieux de l'action (P840) depuis Wikidata | `scripts/fetch_wikidata.py` → `data/wikidata.json` | Oui |
| Visites et circuits depuis les API partenaires | `scripts/fetch_offers.py` → `data/offres.json` | Oui, une fois les clés obtenues |
| Construction des pages, plan du site (sitemap) | `scripts/build.py` → `dist/` | Oui |
| Publication | `.github/workflows/mise-a-jour.yml` | Oui : chaque lundi (avec Wikidata et offres), et à chaque modification du code (reconstruction seule) |

Pour relancer Wikidata sans attendre lundi : onglet **Actions → Mise à jour du site → Run workflow**.

Sans clé d'API, le bloc « Y aller » affiche des liens de recherche vers GetYourGuide et Viator. Si les identifiants d'affiliation sont définis, ils sont ajoutés automatiquement aux liens.

## Essayer en local

```bash
pip install -r requirements.txt
python scripts/fetch_wikidata.py   # facultatif, nécessite un accès à internet
python scripts/build.py            # le site est généré dans dist/
python -m http.server -d dist 8000 # puis ouvrir http://localhost:8000
```

`python scripts/build.py --apercu` produit une version sans tuiles OpenStreetMap ni pages par œuvre, utilisée pour l'aperçu sur claude.ai.

## Mise en ligne sur GitHub Pages

1. Créer un dépôt GitHub et y pousser ce dossier.
2. Dans le dépôt, ouvrir **Settings → Pages**, puis choisir **GitHub Actions** comme source.
3. Renseigner `url_site` dans `config.yaml` avec l'adresse du site.
4. Facultatif : ajouter les secrets dans **Settings → Secrets and variables → Actions** :
   - `GYG_PARTNER_ID`, `VIATOR_PID` : identifiants d'affiliation, ajoutés aux liens. Le nom exact des paramètres est à confirmer lors de l'inscription.
   - `VIATOR_API_KEY`, `GYG_API_KEY` : accès aux API partenaires, accordé par chaque plateforme après examen du site.
5. Lancer le workflow « Mise à jour du site » depuis l'onglet **Actions**.

## À faire avant un lancement public

- [ ] Vérifier chaque lieu et ses coordonnées. Contrôler les identifiants Wikidata marqués `a_verifier` dans `data/wikidata.json`.
- [ ] S'inscrire aux programmes d'affiliation GetYourGuide et Viator.
- [ ] Valider le format de réponse de l'API Viator dans `fetch_offers.py`. Les appels suivent la documentation publique, mais n'ont pas été testés sans clé.
- [ ] Ajouter les mentions légales, la politique de confidentialité et un bandeau cookies si des cookies d'affiliation sont déposés.
- [ ] Choisir un nom définitif et un nom de domaine. « CinéVoyage » est provisoire.
- [ ] Faire relire les points juridiques (images, marques) par un juriste.

## Visuels

- **Illustrations** : `scripts/illustrations.py` assemble des motifs vectoriels (montagnes, châteaux, côtes, villes…) selon `data/illustrations.yaml`, une fiche par œuvre. Une nouvelle œuvre = quelques lignes dans ce fichier. On dessine des lieux réels, jamais de personnage d'œuvre, de logo ni d'élément propre à un film. Seule figure humaine : le « voyageur », silhouette anonyme inventée pour le site (motif `voyageur`).
- **Photos des lieux** : fichiers Wikimedia Commons liés aux lieux dans Wikidata. Le script récupère miniature, auteur et licence ; une photo sans licence connue n'est pas affichée. Le crédit apparaît sous chaque photo.

## Choix techniques

- **Aucune image de film** : seules des photos libres des lieux (Wikimedia Commons, via Wikidata) sont affichées.
- **IMDb n'est pas utilisé** : ses conditions interdisent la réutilisation. TMDB n'est pas branché, car son usage commercial nécessite un contrat.
- La carte utilise Leaflet. Le vrai site affiche les tuiles OpenStreetMap ; l'aperçu, un fond vectoriel Natural Earth (`static/land.json`).
