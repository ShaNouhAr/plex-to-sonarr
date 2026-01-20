#!/usr/bin/env python3
"""
Script pour ajouter toutes les séries Plex dans Sonarr en mode "future episodes"
Version parallèle pour plus de rapidité
"""

import os
import sys

# Fix encodage Windows pour les emojis
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from plexapi.server import PlexServer
from plexapi.myplex import MyPlexAccount
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

# Configuration Plex
PLEX_URL = os.getenv("PLEX_URL", "")
PLEX_TOKEN = os.getenv("PLEX_TOKEN")

# Configuration Sonarr
SONARR_URL = os.getenv("SONARR_URL", "http://localhost:8989")
SONARR_API_KEY = os.getenv("SONARR_API_KEY")

# Configuration par défaut pour Sonarr
SONARR_ROOT_FOLDER = os.getenv("SONARR_ROOT_FOLDER", "/tv")
SONARR_QUALITY_PROFILE = os.getenv("SONARR_QUALITY_PROFILE", "1")

# Nombre de threads parallèles (ajustable)
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "10"))

# Lock pour l'affichage thread-safe
print_lock = Lock()

# Compteurs thread-safe
class Stats:
    def __init__(self):
        self.added = 0
        self.already_exists = 0
        self.errors = 0
        self.lock = Lock()
    
    def increment_added(self):
        with self.lock:
            self.added += 1
    
    def increment_exists(self):
        with self.lock:
            self.already_exists += 1
    
    def increment_errors(self):
        with self.lock:
            self.errors += 1


def safe_print(*args, **kwargs):
    """Print thread-safe"""
    with print_lock:
        print(*args, **kwargs)


def get_plex_series():
    """Récupère toutes les séries depuis Plex"""
    safe_print("📺 Connexion à Plex...")
    
    try:
        if "plex.tv" in PLEX_URL.lower() or not PLEX_URL:
            safe_print("🔑 Connexion via plex.tv...")
            account = MyPlexAccount(token=PLEX_TOKEN)
            
            resources = [r for r in account.resources() if r.product == "Plex Media Server"]
            
            if not resources:
                safe_print("❌ Aucun serveur Plex trouvé sur votre compte")
                sys.exit(1)
            
            if len(resources) == 1:
                server_resource = resources[0]
            else:
                safe_print("\n📡 Serveurs Plex disponibles:")
                for i, r in enumerate(resources):
                    safe_print(f"   [{i}] {r.name}")
                server_resource = resources[0]
            
            safe_print(f"📡 Connexion au serveur: {server_resource.name}")
            plex = server_resource.connect()
        else:
            plex = PlexServer(PLEX_URL, PLEX_TOKEN)
            
    except Exception as e:
        safe_print(f"❌ Erreur de connexion à Plex: {e}")
        sys.exit(1)
    
    series = []
    
    for section in plex.library.sections():
        if section.type == "show":
            safe_print(f"📁 Bibliothèque trouvée: {section.title}")
            for show in section.all():
                series.append({
                    "title": show.title,
                    "year": show.year,
                    "tvdb_id": None,
                })
    
    safe_print(f"✅ {len(series)} série(s) trouvée(s) dans Plex")
    return series


def get_sonarr_headers():
    """Retourne les headers pour l'API Sonarr"""
    return {
        "X-Api-Key": SONARR_API_KEY,
        "Content-Type": "application/json"
    }


def get_existing_sonarr_series():
    """Récupère les séries déjà présentes dans Sonarr"""
    safe_print("🔍 Récupération des séries existantes dans Sonarr...")
    
    try:
        response = requests.get(
            f"{SONARR_URL}/api/v3/series",
            headers=get_sonarr_headers()
        )
        response.raise_for_status()
        existing = {s["title"].lower(): s for s in response.json()}
        safe_print(f"✅ {len(existing)} série(s) déjà dans Sonarr")
        return existing
    except Exception as e:
        safe_print(f"❌ Erreur lors de la récupération des séries Sonarr: {e}")
        sys.exit(1)


def search_series_on_sonarr(title, year=None):
    """Recherche une série sur Sonarr (via TVDB)"""
    try:
        params = {"term": title}
        response = requests.get(
            f"{SONARR_URL}/api/v3/series/lookup",
            headers=get_sonarr_headers(),
            params=params,
            timeout=30
        )
        response.raise_for_status()
        results = response.json()
        
        if not results:
            return None
        
        if year:
            for result in results:
                if result.get("year") == year:
                    return result
        
        return results[0]
    except Exception:
        return None


def get_root_folders():
    """Récupère les dossiers racine configurés dans Sonarr"""
    try:
        response = requests.get(
            f"{SONARR_URL}/api/v3/rootfolder",
            headers=get_sonarr_headers()
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        safe_print(f"❌ Erreur lors de la récupération des dossiers racine: {e}")
        return []


def get_quality_profiles():
    """Récupère les profils de qualité configurés dans Sonarr"""
    try:
        response = requests.get(
            f"{SONARR_URL}/api/v3/qualityprofile",
            headers=get_sonarr_headers()
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        safe_print(f"❌ Erreur lors de la récupération des profils de qualité: {e}")
        return []


def add_series_to_sonarr(series_data, root_folder_path, quality_profile_id):
    """Ajoute une série à Sonarr en mode future episodes"""
    
    payload = {
        "tvdbId": series_data["tvdbId"],
        "title": series_data["title"],
        "qualityProfileId": int(quality_profile_id),
        "titleSlug": series_data["titleSlug"],
        "images": series_data.get("images", []),
        "seasons": series_data.get("seasons", []),
        "rootFolderPath": root_folder_path,
        "monitored": True,
        "monitorNewItems": "all",
        "seasonFolder": True,
        "addOptions": {
            "monitor": "future",
            "searchForMissingEpisodes": False,
            "searchForCutoffUnmetEpisodes": False
        }
    }
    
    try:
        response = requests.post(
            f"{SONARR_URL}/api/v3/series",
            headers=get_sonarr_headers(),
            json=payload,
            timeout=30
        )
        
        if response.status_code == 201:
            return True, "Ajoutée"
        elif response.status_code == 400:
            error_msg = response.json()
            if "already been added" in str(error_msg).lower():
                return False, "Déjà présente"
            return False, f"Erreur: {error_msg}"
        else:
            return False, f"Erreur HTTP {response.status_code}"
    except Exception as e:
        return False, f"Exception: {e}"


def process_series(series, index, total, existing_series, root_folder, quality_profile_id, stats):
    """Traite une série (recherche + ajout) - exécuté en parallèle"""
    title = series["title"]
    year = series["year"]
    
    # Vérifier si la série existe déjà dans Sonarr
    if title.lower() in existing_series:
        safe_print(f"[{index}/{total}] ⏭️  {title} - Déjà dans Sonarr")
        stats.increment_exists()
        return
    
    # Rechercher la série sur TVDB via Sonarr
    series_data = search_series_on_sonarr(title, year)
    
    if not series_data:
        safe_print(f"[{index}/{total}] ❌ {title} - Non trouvée sur TVDB")
        stats.increment_errors()
        return
    
    # Ajouter la série
    success, message = add_series_to_sonarr(series_data, root_folder, quality_profile_id)
    
    if success:
        safe_print(f"[{index}/{total}] ✅ {title} - {message}")
        stats.increment_added()
    elif "Déjà présente" in message:
        safe_print(f"[{index}/{total}] ⏭️  {title} - {message}")
        stats.increment_exists()
    else:
        safe_print(f"[{index}/{total}] ❌ {title} - {message}")
        stats.increment_errors()


def main():
    print("=" * 60)
    print("🎬 PLEX TO SONARR - Synchronisation des séries")
    print(f"⚡ Mode parallèle ({MAX_WORKERS} threads)")
    print("=" * 60)
    print()
    
    # Vérification de la configuration
    if not PLEX_TOKEN:
        print("❌ PLEX_TOKEN non défini. Créez un fichier .env avec votre token.")
        print("   Pour obtenir votre token: https://support.plex.tv/articles/204059436/")
        sys.exit(1)
    
    if not SONARR_API_KEY:
        print("❌ SONARR_API_KEY non définie. Ajoutez-la dans le fichier .env")
        print("   Trouvez votre clé API dans Sonarr: Settings > General > API Key")
        sys.exit(1)
    
    # Récupérer les dossiers racine et profils de qualité
    print("⚙️ Récupération de la configuration Sonarr...")
    root_folders = get_root_folders()
    quality_profiles = get_quality_profiles()
    
    if not root_folders:
        print("❌ Aucun dossier racine configuré dans Sonarr")
        sys.exit(1)
    
    if not quality_profiles:
        print("❌ Aucun profil de qualité configuré dans Sonarr")
        sys.exit(1)
    
    # Afficher les options disponibles
    print("\n📂 Dossiers racine disponibles:")
    for i, folder in enumerate(root_folders):
        print(f"   [{i}] {folder['path']}")
    
    print("\n🎯 Profils de qualité disponibles:")
    for profile in quality_profiles:
        print(f"   [{profile['id']}] {profile['name']}")
    
    # Utiliser le premier dossier racine par défaut ou celui configuré
    root_folder = root_folders[0]["path"]
    if SONARR_ROOT_FOLDER != "/tv":
        for folder in root_folders:
            if folder["path"] == SONARR_ROOT_FOLDER:
                root_folder = SONARR_ROOT_FOLDER
                break
    
    # Utiliser le premier profil de qualité par défaut ou celui configuré
    quality_profile_id = quality_profiles[0]["id"]
    try:
        configured_id = int(SONARR_QUALITY_PROFILE)
        for profile in quality_profiles:
            if profile["id"] == configured_id:
                quality_profile_id = configured_id
                break
    except ValueError:
        pass
    
    print(f"\n📍 Dossier racine utilisé: {root_folder}")
    print(f"🎯 Profil de qualité utilisé: {quality_profile_id}")
    print()
    
    # Récupérer les séries Plex
    plex_series = get_plex_series()
    
    if not plex_series:
        print("ℹ️ Aucune série trouvée dans Plex")
        return
    
    # Récupérer les séries existantes dans Sonarr
    existing_series = get_existing_sonarr_series()
    
    # Statistiques thread-safe
    stats = Stats()
    
    print("\n" + "=" * 60)
    print(f"🚀 Traitement de {len(plex_series)} séries ({MAX_WORKERS} en parallèle)...")
    print("=" * 60 + "\n")
    
    # Traitement parallèle avec ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = []
        
        for i, series in enumerate(plex_series, 1):
            future = executor.submit(
                process_series,
                series,
                i,
                len(plex_series),
                existing_series,
                root_folder,
                quality_profile_id,
                stats
            )
            futures.append(future)
        
        # Attendre que toutes les tâches soient terminées
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                safe_print(f"❌ Erreur inattendue: {e}")
    
    # Résumé final
    print("\n" + "=" * 60)
    print("📊 RÉSUMÉ")
    print("=" * 60)
    print(f"✅ Séries ajoutées:        {stats.added}")
    print(f"⏭️  Déjà présentes:        {stats.already_exists}")
    print(f"❌ Erreurs/Non trouvées:   {stats.errors}")
    print(f"📺 Total traité:           {len(plex_series)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
