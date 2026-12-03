# core/data_manager.py
"""
Gestionnaire central des données CSV pour l'application.
"""

from typing import Dict, List, Optional, Union, Tuple, Any
import pandas as pd
import os
import json
import logging
import threading
import shutil
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

class DataManagerError(Exception):
    """Exception personnalisée pour les erreurs du DataManager."""
    pass

class DataValidationError(DataManagerError):
    """Exception pour les erreurs de validation des données."""
    pass

class FileNotFoundError(DataManagerError):
    """Exception pour les fichiers de données manquants."""
    pass

class DataManager:
    """
    Classe pour gérer toutes les opérations sur les données CSV.
    """
    
    def __init__(self, data_folder="data"):
        """Initialise le gestionnaire de données."""
        # Configuration des chemins
        self.data_folder = Path(data_folder)
        self.zones_folder = self.data_folder / "zones"
        self.exports_folder = self.data_folder / "exports"
        self.backups_folder = self.data_folder / "backups"
        
        # Registre SQLite des permis (niveau 4) : source principale
        # du contrôle des conflits, fusionnée avec le fichier CSV
        # historique par check_existing_permis. Rattaché après coup
        # par set_registre, car le registre vit dans le même dossier
        # de données mais s'ouvre indépendamment.
        self._registre = None

        # Thread lock pour les opérations concurrentes
        self._lock = threading.Lock()
        
        # Cache des données
        self._zones_cache = {}
        self._cache_timestamp = {}
        
        # Initialisation
        self._create_directories()
        self._initialize_basic_data()
        self._load_all_data()
    
    def _create_directories(self):
        """Crée les répertoires nécessaires s'ils n'existent pas."""
        directories = [
            self.data_folder,
            self.zones_folder,
            self.exports_folder,
            self.backups_folder
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Répertoire vérifié/créé : {directory}")
    
    def _initialize_basic_data(self):
        """Initialise les fichiers de données de base s'ils n'existent pas."""
        try:
            # Fichier activités
            activites_file = self.data_folder / "activites.csv"
            if not activites_file.exists():
                activites_data = [
                    {"id": 1, "nom": "Maintenance", "description": "Maintenance générale", "niveau_risque": "Moyen"},
                    {"id": 2, "nom": "Soudure", "description": "Travaux de soudure", "niveau_risque": "Élevé"},
                    {"id": 3, "nom": "Électricité", "description": "Travaux électriques", "niveau_risque": "Élevé"},
                    {"id": 4, "nom": "Nettoyage", "description": "Nettoyage et entretien", "niveau_risque": "Faible"},
                    {"id": 5, "nom": "Travail à chaud", "description": "Travaux à chaud", "niveau_risque": "Très élevé"}
                ]
                df = pd.DataFrame(activites_data)
                df.to_csv(activites_file, index=False, encoding='utf-8')
                logger.info(f"Fichier {activites_file} créé")
            
            # Fichier zones
            zones_file = self.data_folder / "zones_info.csv"
            if not zones_file.exists():
                zones_data = [
                    {"id": 1, "nom": "Zone 1 - Réception matières premières", "description": "Zone de réception", "niveau_securite": "Standard"},
                    {"id": 2, "nom": "Zone 2 - Production", "description": "Zone de production principale", "niveau_securite": "Élevé"},
                    {"id": 3, "nom": "Zone 3 - Stockage", "description": "Zone de stockage", "niveau_securite": "Standard"},
                    {"id": 4, "nom": "Zone 4 - Laboratoire", "description": "Zone laboratoire", "niveau_securite": "Très élevé"}
                ]
                df = pd.DataFrame(zones_data)
                df.to_csv(zones_file, index=False, encoding='utf-8')
                logger.info(f"Fichier {zones_file} créé")
            
            # Fichier incompatibilités
            incomp_file = self.data_folder / "incompatibilites_globales.csv"
            if not incomp_file.exists():
                incomp_data = [
                    {"activite1_id": 2, "activite2_id": 3, "raison": "Risque d'incendie", "niveau": "Critique"},
                    {"activite1_id": 2, "activite2_id": 4, "raison": "Vapeurs toxiques", "niveau": "Élevé"},
                    {"activite1_id": 5, "activite2_id": 3, "raison": "Risque d'explosion", "niveau": "Critique"}
                ]
                df = pd.DataFrame(incomp_data)
                df.to_csv(incomp_file, index=False, encoding='utf-8')
                logger.info(f"Fichier {incomp_file} créé")
            
            # Créer des fichiers de zone d'exemple
            self._create_sample_zone_files()
            
        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation des données : {e}")
    
    def _create_sample_zone_files(self):
        """Crée des fichiers de zone d'exemple."""
        try:
            for zone_id in [1, 2, 3, 4]:
                zone_file = self.zones_folder / f"zone{zone_id}.csv"
                if not zone_file.exists():
                    zone_data = [
                        {
                            "numero": 1,
                            "travaux": "Maintenance",
                            "risques": "Chute d'objets",
                            "consequences": "Blessures légères",
                            "criticite": "Faible",
                            "evaluation": "Acceptable",
                            "mesures_prevention": "Port du casque obligatoire",
                            "travaux_incompatibles": "Travail à chaud"
                        },
                        {
                            "numero": 2,
                            "travaux": "Soudure",
                            "risques": "Incendie, vapeurs",
                            "consequences": "Brûlures, intoxication",
                            "criticite": "Élevée",
                            "evaluation": "Surveillance requise",
                            "mesures_prevention": "Extincteur, ventilation",
                            "travaux_incompatibles": "Électricité, Nettoyage"
                        },
                        {
                            "numero": 3,
                            "travaux": "Pour tous les types de travaux",
                            "risques": "Risques généraux",
                            "consequences": "Variables",
                            "criticite": "Variable",
                            "evaluation": "Selon activité",
                            "mesures_prevention": "EPI obligatoires",
                            "travaux_incompatibles": ""
                        }
                    ]
                    df = pd.DataFrame(zone_data)
                    df.to_csv(zone_file, index=False, encoding='utf-8')
                    logger.info(f"Fichier zone {zone_id} créé")
        except Exception as e:
            logger.error(f"Erreur création fichiers zones : {e}")
    
    def _load_all_data(self):
        """Charge toutes les données en mémoire."""
        try:
            logger.info("Chargement des données...")
            
            # Chargement des données de référence
            self.activites = pd.read_csv(str(self.data_folder / "activites.csv"))
            logger.info(f"Activités chargées : {len(self.activites)} entrées")
            
            self.zones_info = pd.read_csv(str(self.data_folder / "zones_info.csv"))
            logger.info(f"Zones chargées : {len(self.zones_info)} entrées")
            
            incomp_file = self.data_folder / "incompatibilites_globales.csv"
            if incomp_file.exists():
                self.incompatibilites = pd.read_csv(str(incomp_file))
                logger.info(f"Incompatibilités globales chargées : {len(self.incompatibilites)} entrées")
            else:
                self.incompatibilites = pd.DataFrame()
            
            # Chargement des zones (avec cache)
            self._load_zones_data()
            
            # Initialisation des permis actifs
            self._load_permis_actifs()
            
            logger.info("Toutes les données chargées avec succès")
            
        except Exception as e:
            logger.error(f"Erreur lors du chargement des données : {str(e)}")
            # Créer des DataFrames vides en cas d'erreur
            self.activites = pd.DataFrame()
            self.zones_info = pd.DataFrame()
            self.incompatibilites = pd.DataFrame()
            self.zones_data = {}
            self.permis_actifs = pd.DataFrame()
    
    def _load_zones_data(self):
        """Charge les données de toutes les zones."""
        self.zones_data = {}
        
        try:
            for zone_file in self.zones_folder.glob('zone*.csv'):
                try:
                    zone_id = zone_file.stem.replace('zone', '')
                    zone_data = pd.read_csv(str(zone_file))
                    
                    # Validation des colonnes requises
                    required_columns = ['numero', 'travaux', 'risques', 'consequences', 
                                      'criticite', 'evaluation', 'mesures_prevention', 
                                      'travaux_incompatibles']
                    
                    missing_columns = [col for col in required_columns if col not in zone_data.columns]
                    if missing_columns:
                        logger.warning(f"Zone {zone_id} - Colonnes manquantes : {missing_columns}")
                    
                    self.zones_data[zone_id] = zone_data
                    self._cache_timestamp[zone_id] = datetime.now()
                    logger.debug(f"Zone {zone_id} chargée : {len(zone_data)} entrées")
                    
                except Exception as e:
                    logger.error(f"Erreur lors du chargement de {zone_file} : {str(e)}")
            
            logger.info(f"Zones chargées : {len(self.zones_data)} zones")
        except Exception as e:
            logger.error(f"Erreur chargement zones : {e}")
            self.zones_data = {}
    
    def _load_permis_actifs(self):
        """Charge ou initialise les permis actifs."""
        self.permis_file = self.data_folder / "permis_actifs.csv"
        
        if self.permis_file.exists():
            try:
                self.permis_actifs = pd.read_csv(str(self.permis_file))
                logger.info(f"Permis actifs chargés : {len(self.permis_actifs)} entrées")
            except Exception as e:
                logger.error(f"Erreur lors du chargement des permis : {str(e)}")
                self._create_empty_permis_dataframe()
        else:
            self._create_empty_permis_dataframe()
    
    def _create_empty_permis_dataframe(self):
        """Crée un DataFrame vide pour les permis."""
        self.permis_actifs = pd.DataFrame(columns=[
            'id', 'operateur', 'delivre_par', 'date_debut', 'date_fin',
            'heure_debut', 'heure_fin', 'activite_id', 'zone_id',
            'description', 'consignes_securite_ok', 'statut',
            'date_creation', 'signature', 'validateur', 'date_validation'
        ])
        logger.info("DataFrame vide créé pour les permis")
    
    # === MÉTHODES PUBLIQUES - ACCÈS AUX DONNÉES ===
    
    def get_activites(self) -> List[Dict]:
        """Retourne la liste des activités sous forme de dictionnaires."""
        if self.activites.empty:
            return []
        return self.activites.to_dict('records')
    
    def get_activites_list(self) -> List[Dict]:
        """Alias pour get_activites."""
        return self.get_activites()
    
    def get_activites_names(self) -> List[str]:
        """Retourne uniquement les noms des activités."""
        if self.activites.empty:
            return []
        return self.activites['nom'].tolist()
    
    def get_activite_by_id(self, activite_id: Union[int, str]) -> Optional[Dict]:
        """Récupère une activité par son ID."""
        if self.activites.empty:
            return None
        try:
            activite = self.activites[self.activites['id'] == int(activite_id)]
            return activite.iloc[0].to_dict() if not activite.empty else None
        except Exception as e:
            logger.error(f"Erreur get_activite_by_id: {e}")
            return None
    
    def get_activite_by_name(self, nom: str) -> Optional[Dict]:
        """Récupère une activité par son nom."""
        if self.activites.empty:
            return None
        try:
            activite = self.activites[self.activites['nom'] == nom]
            return activite.iloc[0].to_dict() if not activite.empty else None
        except Exception as e:
            logger.error(f"Erreur get_activite_by_name: {e}")
            return None
    
    def get_activite_id_by_name(self, nom: str) -> Optional[int]:
        """Récupère l'ID d'une activité par son nom."""
        activite = self.get_activite_by_name(nom)
        return activite['id'] if activite else None
    
    def get_zones(self) -> List[Dict]:
        """Retourne la liste des zones sous forme de dictionnaires."""
        if self.zones_info.empty:
            return []
        return self.zones_info.to_dict('records')
    
    def get_zones_list(self) -> List[Dict]:
        """Alias pour get_zones."""
        return self.get_zones()
    
    def get_zones_names(self) -> List[str]:
        """Retourne uniquement les noms des zones."""
        if self.zones_info.empty:
            return []
        return self.zones_info['nom'].tolist()
    
    def get_zone_by_id(self, zone_id: Union[int, str]) -> Optional[Dict]:
        """Récupère une zone par son ID."""
        if self.zones_info.empty:
            return None
        try:
            zone = self.zones_info[self.zones_info['id'] == int(zone_id)]
            return zone.iloc[0].to_dict() if not zone.empty else None
        except Exception as e:
            logger.error(f"Erreur get_zone_by_id: {e}")
            return None
    
    def get_zone_by_name(self, nom: str) -> Optional[Dict]:
        """Récupère une zone par son nom."""
        if self.zones_info.empty:
            return None
        try:
            zone = self.zones_info[self.zones_info['nom'] == nom]
            return zone.iloc[0].to_dict() if not zone.empty else None
        except Exception as e:
            logger.error(f"Erreur get_zone_by_name: {e}")
            return None
    
    def get_zone_id_by_name(self, nom: str) -> Optional[int]:
        """Récupère l'ID d'une zone par son nom."""
        zone = self.get_zone_by_name(nom)
        return zone['id'] if zone else None
    
    def get_zone_data(self, zone_id: Union[int, str]) -> pd.DataFrame:
        """Récupère les données d'une zone spécifique."""
        zone_id_str = str(zone_id)
        
        # Vérifier le cache
        if zone_id_str in self.zones_data:
            return self.zones_data[zone_id_str].copy()
        
        # Charger depuis le fichier si pas en cache
        zone_file = self.zones_folder / f"zone{zone_id_str}.csv"
        if zone_file.exists():
            try:
                zone_data = pd.read_csv(str(zone_file))
                self.zones_data[zone_id_str] = zone_data
                self._cache_timestamp[zone_id_str] = datetime.now()
                return zone_data.copy()
            except Exception as e:
                logger.error(f"Erreur lors du chargement de la zone {zone_id} : {str(e)}")
        
        logger.warning(f"Zone {zone_id} introuvable")
        return pd.DataFrame()
    
    def get_incompatibilites_globales(self) -> List[Dict]:
        """Retourne la liste des incompatibilités globales."""
        if self.incompatibilites.empty:
            return []
        return self.incompatibilites.to_dict('records')
    
    def get_risks_for_activity(self, zone_id: Union[int, str], activite_nom: str) -> List[Dict]:
        """Récupère les risques associés à une activité dans une zone."""
        zone_data = self.get_zone_data(zone_id)
        if zone_data.empty:
            logger.warning(f"Aucune donnée pour la zone {zone_id}")
            return []
        
        # Recherche des risques spécifiques à l'activité
        filtered = zone_data[zone_data['travaux'] == activite_nom]
        
        # Si aucun risque spécifique, retourner les risques généraux
        if filtered.empty:
            filtered = zone_data[zone_data['travaux'] == "Pour tous les types de travaux"]
            if filtered.empty:
                logger.warning(f"Aucun risque trouvé pour {activite_nom} dans la zone {zone_id}")
                return []
        
        return filtered.to_dict('records')
    
    def get_incompatibilites_for_activity(self, zone_id: Union[int, str], activite_nom: str) -> List[str]:
        """Récupère les activités incompatibles pour une activité dans une zone."""
        incompatibilites = []
        
        # 1. Incompatibilités spécifiques à la zone
        zone_data = self.get_zone_data(zone_id)
        if not zone_data.empty:
            activity_data = zone_data[zone_data['travaux'] == activite_nom]
            
            for _, row in activity_data.iterrows():
                if pd.notna(row['travaux_incompatibles']) and row['travaux_incompatibles']:
                    # Diviser la chaîne et nettoyer
                    incomp_list = [x.strip() for x in str(row['travaux_incompatibles']).split(',')]
                    incompatibilites.extend(incomp_list)
        
        # 2. Incompatibilités globales
        activite_id = self.get_activite_id_by_name(activite_nom)
        if activite_id:
            global_incomp = self._get_global_incompatibilities(activite_id)
            incompatibilites.extend(global_incomp)
        
        # Nettoyer et retourner la liste unique
        return list(set([x for x in incompatibilites if x and x.strip()]))
    
    def _get_global_incompatibilities(self, activite_id: int) -> List[str]:
        """Récupère les incompatibilités globales pour une activité."""
        incomp_names = []
        
        if self.incompatibilites.empty:
            return incomp_names
        
        try:
            # Chercher les incompatibilités où cette activité est impliquée
            mask1 = self.incompatibilites['activite1_id'] == activite_id
            mask2 = self.incompatibilites['activite2_id'] == activite_id
            related = self.incompatibilites[mask1 | mask2]
            
            for _, row in related.iterrows():
                # Récupérer l'ID de l'activité incompatible
                other_id = row['activite2_id'] if row['activite1_id'] == activite_id else row['activite1_id']
                
                # Récupérer le nom de l'activité
                other_activity = self.get_activite_by_id(other_id)
                if other_activity:
                    incomp_names.append(other_activity['nom'])
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des incompatibilités globales : {str(e)}")
        
        return incomp_names
    
    # === MÉTHODES DE GESTION DES PERMIS ===
    
    def save_permis(self, permis_data: Dict) -> Tuple[bool, str]:
        """Enregistre un nouveau permis ou met à jour un permis existant."""
        with self._lock:
            try:
                # Créer une sauvegarde avant modification
                self._backup_permis_file()
                
                # Normaliser les données
                normalized_data = self._normalize_permis_data(permis_data)
                if not normalized_data:
                    return False, "Erreur de normalisation des données"
                
                # Création d'un nouveau permis
                if 'id' not in normalized_data or not normalized_data['id']:
                    permis_id = self._generate_permis_id()
                    normalized_data['id'] = permis_id
                    normalized_data['date_creation'] = datetime.now().strftime('%Y-%m-%d')
                    normalized_data['statut'] = 'brouillon'
                    
                    # Ajouter le nouveau permis
                    new_row = pd.DataFrame([normalized_data])
                    self.permis_actifs = pd.concat([self.permis_actifs, new_row], ignore_index=True)
                    
                else:
                    # Mise à jour d'un permis existant
                    permis_id = normalized_data['id']
                    index = self.permis_actifs[self.permis_actifs['id'] == permis_id].index
                    
                    if index.empty:
                        return False, f"Permis {permis_id} introuvable"
                    
                    # Mettre à jour les données
                    for key, value in normalized_data.items():
                        self.permis_actifs.at[index[0], key] = value
                
                # Sauvegarder dans le fichier CSV
                self.permis_actifs.to_csv(self.permis_file, index=False)
                logger.info(f"Permis {permis_id} sauvegardé avec succès")
                
                return True, permis_id
                
            except Exception as e:
                logger.error(f"Erreur lors de la sauvegarde du permis : {str(e)}")
                return False, f"Erreur de sauvegarde : {str(e)}"
    
    def _normalize_permis_data(self, permis_data: Dict) -> Optional[Dict]:
        """Normalise les données d'un permis avant sauvegarde."""
        try:
            normalized = permis_data.copy()
            
            # Convertir les noms en IDs si nécessaire
            if 'activite' in normalized and 'activite_id' not in normalized:
                activite_id = self.get_activite_id_by_name(normalized['activite'])
                if activite_id:
                    normalized['activite_id'] = activite_id
                    if 'activite' in normalized:
                        del normalized['activite']
                else:
                    logger.error(f"Activité '{normalized['activite']}' introuvable")
                    return None
            
            if 'zone' in normalized and 'zone_id' not in normalized:
                zone_id = self.get_zone_id_by_name(normalized['zone'])
                if zone_id:
                    normalized['zone_id'] = zone_id
                    if 'zone' in normalized:
                        del normalized['zone']
                else:
                    logger.error(f"Zone '{normalized['zone']}' introuvable")
                    return None
            
            # Convertir les booléens
            if 'consignes_securite_ok' in normalized:
                normalized['consignes_securite_ok'] = bool(normalized['consignes_securite_ok'])
            
            return normalized
            
        except Exception as e:
            logger.error(f"Erreur de normalisation : {str(e)}")
            return None
    
    def _generate_permis_id(self) -> str:
        """Génère un ID unique pour un nouveau permis."""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        return f"PT{timestamp}"
    
    def _backup_permis_file(self):
        """Crée une sauvegarde du fichier des permis."""
        if self.permis_file.exists():
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_name = f"permis_actifs_backup_{timestamp}.csv"
            backup_path = self.backups_folder / backup_name
            
            try:
                shutil.copy2(self.permis_file, backup_path)
                logger.debug(f"Sauvegarde créée : {backup_path}")
            except Exception as e:
                logger.warning(f"Erreur lors de la sauvegarde : {str(e)}")
    
    def get_permis_by_id(self, permis_id: str) -> Optional[Dict]:
        """Récupère un permis par son ID avec toutes les informations enrichies."""
        if self.permis_actifs.empty:
            return None
        
        try:
            permis = self.permis_actifs[self.permis_actifs['id'] == permis_id]
            if permis.empty:
                return None
            
            # Enrichir les données avec les noms
            permis_dict = permis.iloc[0].to_dict()
            return self._enrich_permis_data(permis_dict)
        except Exception as e:
            logger.error(f"Erreur get_permis_by_id: {e}")
            return None
    
    def _enrich_permis_data(self, permis_data: Dict) -> Dict:
        """Enrichit les données d'un permis avec les noms correspondant aux IDs."""
        enriched = permis_data.copy()
        
        # Ajouter le nom de l'activité
        if 'activite_id' in enriched:
            activite = self.get_activite_by_id(enriched['activite_id'])
            if activite:
                enriched['activite_nom'] = activite['nom']
        
        # Ajouter le nom de la zone
        if 'zone_id' in enriched:
            zone = self.get_zone_by_id(enriched['zone_id'])
            if zone:
                enriched['zone_nom'] = zone['nom']
        
        return enriched
    
    def list_active_permis(self) -> List[Dict]:
        """Liste tous les permis actifs avec données enrichies."""
        if self.permis_actifs.empty:
            return []
        
        try:
            active = self.permis_actifs[
                self.permis_actifs['statut'].isin(['validé', 'en cours'])
            ]
            
            # Enrichir toutes les données
            enriched_list = []
            for _, row in active.iterrows():
                enriched = self._enrich_permis_data(row.to_dict())
                enriched_list.append(enriched)
            
            return enriched_list
        except Exception as e:
            logger.error(f"Erreur list_active_permis: {e}")
            return []
    
    # === MÉTHODES UTILITAIRES ===
    
    def reload_data(self):
        """Recharge toutes les données depuis les fichiers."""
        logger.info("Rechargement des données...")
        self._zones_cache.clear()
        self._cache_timestamp.clear()
        self._load_all_data()
        logger.info("Données rechargées")
    
    def get_statistics(self) -> Dict:
        """Retourne des statistiques sur les données."""
        return {
            'nb_activites': len(self.activites) if not self.activites.empty else 0,
            'nb_zones': len(self.zones_info) if not self.zones_info.empty else 0,
            'nb_permis_actifs': len(self.permis_actifs) if not self.permis_actifs.empty else 0,
            'nb_incompatibilites': len(self.incompatibilites) if not self.incompatibilites.empty else 0,
            'zones_chargees': len(self.zones_data)
        }
    
    def clear_cache(self):
        """Vide le cache des données."""
        self._zones_cache.clear()
        self._cache_timestamp.clear()
        logger.info("Cache vidé")


    # === REGISTRE SQLITE : SOURCE DU CONTROLE DES CONFLITS ===

    def set_registre(self, registre):
        """Rattache le registre SQLite des permis au gestionnaire.

        Depuis le niveau 4, le registre est la source principale du
        contrôle des conflits : check_existing_permis fusionne les
        permis occupants du registre (statuts approuve et actif)
        avec les permis du fichier CSV historique. Sans registre
        rattaché, le comportement historique (CSV seul) est conservé.
        """
        self._registre = registre

    @property
    def registre(self):
        """Le registre SQLite rattaché, ou None."""
        return self._registre

    def check_existing_permis(self, zone_id, date_debut: str, date_fin: str):
        """
        Retourne les permis existants d'une zone sur une période.

        Méthode appelée par le gestionnaire de compatibilité pour
        détecter les conflits avec les permis existants. Un permis
        est retenu lorsque sa zone correspond et que sa période
        chevauche, même partiellement, la période demandée.

        Deux sources sont fusionnées :

        - le registre SQLite, s'il est rattaché (set_registre) :
          seuls ses permis occupants (statuts approuve et actif)
          comptent ;
        - le fichier CSV historique des permis actifs : toutes ses
          lignes comptent, comme avant (ce fichier ne contient par
          construction que des permis en vigueur).

        Règle de fusion sans doublon : lorsqu'un permis existe dans
        les deux sources, son identifiant source fait le lien et la
        version du registre fait foi (son statut du cycle de vie
        prime sur la ligne CSV). La colonne 'source' du résultat
        indique la provenance de chaque ligne ('registre' ou 'csv').

        Args:
            zone_id: Identifiant de la zone
            date_debut: Date de début de la période demandée (ISO)
            date_fin: Date de fin de la période demandée (ISO)

        Returns:
            DataFrame des permis en conflit potentiel,
            vide si aucun permis ne chevauche la période
        """
        try:
            # 1. Permis du fichier CSV historique.
            resultat_csv = pd.DataFrame()
            if self.permis_actifs is not None and not self.permis_actifs.empty:
                df = self.permis_actifs
                masque_zone = df['zone_id'].astype(str) == str(zone_id)
                masque_periode = (
                    (df['date_debut'].astype(str) <= str(date_fin))
                    & (df['date_fin'].astype(str) >= str(date_debut))
                )
                resultat_csv = df[masque_zone & masque_periode].copy()
                if not resultat_csv.empty:
                    resultat_csv['source'] = 'csv'

            # 2. Permis occupants du registre SQLite.
            lignes_registre = []
            if self._registre is not None:
                lignes_registre = self._registre.lignes_permis_occupants(
                    zone_id, date_debut, date_fin)

            if not lignes_registre:
                return resultat_csv

            df_registre = pd.DataFrame(lignes_registre)

            if resultat_csv.empty:
                return df_registre

            # 3. Fusion sans doublon : l'identifiant source fait le
            # lien, la version du registre remplace la ligne CSV.
            ids_registre = set(df_registre['id'].astype(str))
            masque_csv_a_garder = ~resultat_csv['id'].astype(str).isin(
                ids_registre)
            return pd.concat(
                [resultat_csv[masque_csv_a_garder], df_registre],
                ignore_index=True)

        except Exception as e:
            logger.error(
                f"Erreur lors de la vérification des permis existants: {e}")
            return pd.DataFrame()

    def get_activite_name_by_id(self, activite_id) -> Optional[str]:
        """
        Retourne le nom d'une activité à partir de son identifiant.

        Pendant inverse de get_activite_id_by_name, utilisé par le
        gestionnaire de compatibilité pour convertir l'identifiant
        d'activité stocké dans un permis en nom lisible.

        Args:
            activite_id: Identifiant de l'activité

        Returns:
            Le nom de l'activité, ou None si elle est introuvable
        """
        activite = self.get_activite_by_id(activite_id)
        return activite['nom'] if activite else None
