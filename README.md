# Plex to Sonarr

Script Python pour synchroniser automatiquement toutes les séries de votre Plex vers Sonarr en mode **"future episodes"** (surveillance des futurs épisodes uniquement).

## 🚀 Fonctionnalités

- Récupère toutes les séries de vos bibliothèques Plex
- Recherche automatiquement chaque série sur TVDB via Sonarr
- Ajoute les séries en mode "future" (ne télécharge que les nouveaux épisodes)
- Ignore les séries déjà présentes dans Sonarr
- Affiche un résumé détaillé à la fin

## 📋 Prérequis

- Python 3.8+
- Un serveur Plex avec des séries TV
- Sonarr v3 ou v4 configuré

## ⚙️ Installation

1. **Cloner ou télécharger le projet**

2. **Installer les dépendances**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configurer les variables d'environnement**

   Copiez `config.example.env` vers `.env` et remplissez vos informations :
   ```bash
   copy config.example.env .env
   ```

   Puis éditez le fichier `.env` :
   ```env
   # Configuration Plex
   PLEX_URL=http://localhost:32400
   PLEX_TOKEN=votre_token_plex_ici

   # Configuration Sonarr
   SONARR_URL=http://localhost:8989
   SONARR_API_KEY=votre_api_key_sonarr_ici
   ```

## 🔑 Obtenir vos identifiants

### Token Plex
1. Connectez-vous sur [plex.tv](https://plex.tv)
2. Ouvrez une série dans votre navigateur
3. Cliquez sur les `...` → "Obtenir des informations"
4. Dans l'URL, cherchez `X-Plex-Token=XXXX`

Ou consultez : https://support.plex.tv/articles/204059436/

### Clé API Sonarr
1. Ouvrez Sonarr
2. Allez dans **Settings → General**
3. Copiez la valeur de **API Key**

## ▶️ Utilisation

```bash
python plex_to_sonarr.py
```

Le script va :
1. Se connecter à Plex et lister toutes vos séries
2. Se connecter à Sonarr et récupérer les séries existantes
3. Pour chaque série Plex non présente dans Sonarr :
   - Rechercher sur TVDB
   - L'ajouter en mode "future episodes"
4. Afficher un résumé des opérations

## 📝 Options avancées

Dans votre fichier `.env`, vous pouvez configurer :

| Variable | Description | Défaut |
|----------|-------------|--------|
| `SONARR_ROOT_FOLDER` | Dossier racine pour les séries | Premier dossier configuré |
| `SONARR_QUALITY_PROFILE` | ID du profil de qualité | Premier profil configuré |

## 🔄 Mode "Future Episodes"

Ce mode configure Sonarr pour :
- ✅ Surveiller les **futurs** épisodes uniquement
- ❌ Ne **pas** télécharger les épisodes manquants déjà diffusés
- ❌ Ne **pas** rechercher automatiquement au moment de l'ajout

C'est idéal quand vous avez déjà les épisodes dans Plex et voulez juste les nouveaux !

## 📜 Licence

MIT
