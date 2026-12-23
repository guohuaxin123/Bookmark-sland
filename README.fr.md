# Île des favoris

[简体中文](README.md) | [English](README.en.md) | [Français](README.fr.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

Un gestionnaire local de favoris utilisant la bibliothèque standard de Python et SQLite. Aucune dépendance n'est nécessaire pour une utilisation locale.

## Lancement local

Dans le répertoire du projet, exécutez :

```sh
python3 app.py
```

Ouvrez http://127.0.0.1:8080 dans votre navigateur. Lors de la première utilisation, créez un compte avec un mot de passe d'au moins 8 caractères. Les autres utilisateurs peuvent créer leur propre compte depuis la page de connexion. Chaque compte possède ses favoris, groupes, catégories et favoris épinglés. Pour changer de port : `PORT=8081 python3 app.py`.

## Fonctionnalités

- Ajouter, modifier et supprimer des favoris ; changer leur nom, URL, groupe et catégorie ; ou les marquer comme favoris.
- Créer, renommer et supprimer des groupes et des catégories depuis **Gérer les groupes et catégories**. Les catégories peuvent être déplacées entre groupes. Déplacez d'abord les favoris hors d'une catégorie avant de la supprimer, et déplacez ou supprimez les catégories d'un groupe avant de supprimer celui-ci.
- Les anciennes bases de données sont migrées automatiquement. Les catégories existantes sont affectées au groupe par défaut et les chemins contenant des groupes sont séparés lors de la migration.
- Parcourir par catégorie et rechercher dans les noms, URL et catégories.
- Sélectionner plusieurs favoris dans **Gestion groupée** pour les supprimer. **Tout effacer** demande le mot de passe du compte et supprime tous les favoris, groupes et catégories, tout en conservant le compte et ses paramètres.
- Importer les fichiers HTML de favoris exportés par un navigateur, en conservant les chemins de dossiers et en ignorant les URL en double.
- Exporter un fichier HTML compatible avec les navigateurs, avec des dossiers imbriqués **groupe → catégorie**. La réimportation restaure ces deux niveaux.
- Les données sont enregistrées dans `bookmarks.db`, dans le répertoire du projet. Arrêtez l'application avant de copier ce fichier pour le sauvegarder.
- La page de connexion renvoie par défaut vers le dépôt GitHub du projet. Définissez `GITHUB_REPOSITORY_URL` pour utiliser une autre URL ; une valeur vide masque le lien.
- Placez une image `.jpg`, `.jpeg`, `.png`, `.webp`, `.avif` ou `.gif` dans `background/`, à la racine du projet, pour personnaliser la page de connexion. Chaque image doit faire au maximum 12 Mio. Sans image compatible, le dégradé par défaut est utilisé ; s'il y en a plusieurs, la première par ordre alphabétique est choisie.

Par défaut, le serveur écoute uniquement sur localhost. Cette version est destinée à un usage personnel local et ne comprend pas de configuration de déploiement public ou de proxy inverse. Créez le premier compte depuis la machine locale.

L'inscription est actuellement ouverte à toute personne pouvant accéder à la page de connexion.

## Exécution avec Docker

Le projet comprend un Dockerfile et `compose.yaml`. Le conteneur exécute l'application WSGI avec Waitress et stocke les favoris dans le volume nommé `bookmarks-data`.

```sh
docker compose up -d --build
docker compose logs -f bookmarks
```

Le port 8080 est exposé uniquement dans le conteneur. Le proxy inverse doit pouvoir accéder au réseau du conteneur ; ce dépôt ne fournit pas de configuration de proxy. Une base locale `bookmarks.db` n'est ni copiée dans le volume ni intégrée à l'image.

Compose monte le répertoire racine `background/` en lecture seule dans le conteneur. Ajoutez ou remplacez une image, puis rechargez la page de connexion. Définissez `GITHUB_REPOSITORY_URL` dans l'environnement Compose ou dans un fichier `.env` pour personnaliser le lien du dépôt.

Arrêtez le service avec `docker compose down`. Le volume nommé est conservé par défaut. Sauvegardez la base et arrêtez les écritures avant de migrer des données existantes.

L'inscription reste ouverte. La construction du conteneur et l'intégration avec un proxy inverse n'ont pas été vérifiées dans cet environnement.

## Classement par IA

Sur la page d'accueil, ouvrez **Paramètres IA**, choisissez un fournisseur et saisissez l'identifiant du modèle ainsi que les clés nécessaires.

- OpenAI Responses et les API compatibles OpenAI acceptent une URL de base personnalisée.
- Claude et Gemini utilisent leurs API natives, relayées par le serveur Bookmark Island.
- Ollama utilise son endpoint natif `/api/chat`. L'URL par défaut est `http://localhost:11434` et désigne l'appareil qui consulte la page. Les API compatibles et Ollama sont appelés directement par le navigateur ; le service doit donc prendre en charge les requêtes CORS.

La recherche Web peut être désactivée, intégrée au modèle ou confiée à Tavily. La recherche intégrée nécessite la prise en charge de l'outil correspondant ; les options Responses et Gemini sont disponibles. Tavily nécessite une clé distincte et transmet les résultats de recherche au modèle choisi. La recherche et les appels au modèle peuvent être facturés séparément.

Utilisez **Suggérer une catégorie** lors de l'ajout ou de la modification d'un favori. Après un import, vous pouvez générer des suggestions, ou choisir **Organisation intelligente** sur la page d'accueil. Les suggestions peuvent être vérifiées et modifiées avant leur application.

Les clés sont conservées dans `sessionStorage` du navigateur. La déconnexion efface la configuration IA de Bookmark Island et les données du compte présentes dans la page. Configurez chaque appareil séparément. Les URL, titres et catégories existantes des favoris sont envoyés au fournisseur de modèle choisi. Lorsque Tavily est activé, les URL et titres sont également envoyés au service de recherche.

## Paramètres personnels

Les **Paramètres** en haut à droite sont enregistrés dans le compte et synchronisés entre les appareils. Ils comprennent le pseudonyme, le titre de la page d'accueil, le thème et sa couleur, la densité et le nombre de colonnes, l'effet au survol des cartes, le tri, l'ouverture des liens, le groupe et la catégorie par défaut, le moteur de recherche et les sections affichées sur l'accueil.

La page de connexion et les paramètres personnels prennent en charge le chinois simplifié, l'anglais, le français, le japonais et le coréen. La langue est synchronisée avec le compte et les suggestions IA suivent la langue actuelle de l'interface.

Avec le tri manuel, utilisez les flèches sur les cartes pour modifier l'ordre. Les visites ne sont comptabilisées que lorsqu'un favori est ouvert depuis la page de navigation. Saisissez une requête puis choisissez **Recherche Web**, ou appuyez sur Entrée pour utiliser le moteur sélectionné.
