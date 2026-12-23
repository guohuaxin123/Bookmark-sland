# Île des favoris

[简体中文](README.md) | [English](README.en.md) | [Français](README.fr.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

Un gestionnaire local de favoris utilisant la bibliothèque standard de Python et SQLite. Aucune dépendance n'est nécessaire pour une utilisation locale.

## Lancement local

Dans le répertoire du projet, exécutez :

```sh
python3 app.py
```

Ouvrez http://127.0.0.1:8080 dans votre navigateur. Lors de la première utilisation, créez un compte avec un nom d'utilisateur, une adresse e-mail et un mot de passe d'au moins 8 caractères. L'adresse e-mail n'est pas vérifiée ; elle sert uniquement à se connecter et ne permet pas de récupérer un mot de passe. Connectez-vous avec le nom d'utilisateur ou l'adresse e-mail. Chaque compte possède ses favoris, groupes, catégories et favoris épinglés. Pour changer de port : `PORT=8081 python3 app.py`. L'exécution directe écoute uniquement localhost. Pour tester les inscriptions localement, définissez explicitement `ALLOW_REGISTRATION=true`.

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

L'exécution locale écoute uniquement localhost. Pour un déploiement public, utilisez le conteneur derrière un proxy inverse HTTPS ; n'exposez pas directement le port de l'application à Internet.

## Exécution avec Docker

Le projet comprend un Dockerfile et `compose.yaml`. Lors d'un push sur `main` ou d'un tag `v*`, GitHub Actions exécute les tests puis publie l'image sur GitHub Container Registry : `ghcr.io/guohuaxin123/bookmark-sland:latest`. Après la première publication, rendez le package Public dans GitHub Packages si les téléchargements anonymes sont nécessaires.

```sh
cp .env.example .env
docker network create proxy
docker compose up -d
docker compose logs -f bookmarks
```

Compose utilise l'image publiée et le réseau Docker externe `proxy`. Si votre proxy utilise un autre réseau, définissez `PROXY_NETWORK` dans `.env`. Un proxy du même réseau peut accéder à `bookmarks:8080` ; un proxy installé sur l'hôte utilise `http://127.0.0.1:8080`. Le port de l'hôte est limité à loopback. Configurez le domaine et le certificat TLS dans le proxy, puis dirigez son upstream vers le conteneur.

Le conteneur fonctionne sans privilèges root, avec un système de fichiers racine en lecture seule et sans capacités Linux supplémentaires. Les données SQLite persistent dans le volume `bookmarks-data`. Le contrôle de santé est disponible sur `/health`. `COOKIE_SECURE=true` est activé par défaut ; l'accès doit donc se faire en HTTPS. La création du premier compte reste possible. Ensuite, `ALLOW_REGISTRATION=false` par défaut. N'ouvrez les inscriptions que si nécessaire et ne désactivez jamais `COOKIE_SECURE` pour un service public.

Le proxy doit conserver l'en-tête `Host` externe et définir les en-têtes de transfert tels que `X-Forwarded-Proto: https` ; l'application ne fait pas confiance aveuglément à ces en-têtes. Configurez une limitation du débit des connexions et une taille maximale du corps de requête (environ 8 Mo pour l'import). N'exposez pas directement le port 8080 et n'utilisez pas l'inscription ouverte avec des utilisateurs non fiables.

Compose monte `background/` en lecture seule. Ajoutez ou remplacez une image puis rechargez la page de connexion. Définissez `GITHUB_REPOSITORY_URL` dans `.env` pour personnaliser le lien. Mise à jour : `docker compose pull && docker compose up -d`.

Arrêtez le service avec `docker compose down`. Le volume nommé est conservé. Sauvegardez la base et arrêtez les écritures avant migration. La base locale `bookmarks.db` n'est pas importée automatiquement dans le volume.

Le dépôt fournit l'image et le point d'entrée du conteneur, mais pas de configuration de domaine, de certificat TLS ou de proxy inverse.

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
