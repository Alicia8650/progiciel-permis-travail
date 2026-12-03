"""
Module de gestion des incompatibilités entre activités dans le progiciel de permis de travail
Gère les incompatibilités à deux niveaux : spécifiques aux zones et globales
"""

import pandas as pd
from typing import List, Dict, Set, Optional, Tuple
from datetime import datetime, timedelta
import logging

# Configuration du logging
logger = logging.getLogger(__name__)

class CompatibilityManager:
    """
    Gestionnaire des incompatibilités entre activités de travail
    """
    
    def __init__(self, data_manager):
        """
        Initialise le gestionnaire d'incompatibilités
        
        Args:
            data_manager: Instance du DataManager pour accéder aux données
        """
        self.data_manager = data_manager
        self._incompatibilites_cache = {}
        self._last_cache_update = None
        self._cache_validity_minutes = 30
        
    def get_activites_incompatibles(self, activite_nom: str, zone_id: int) -> List[str]:
        """
        Récupère toutes les activités incompatibles avec une activité donnée dans une zone
        
        Args:
            activite_nom: Nom de l'activité
            zone_id: ID de la zone
            
        Returns:
            Liste des noms d'activités incompatibles
        """
        try:
            # Utilisation du cache si valide
            cache_key = f"{activite_nom}_{zone_id}"
            if self._is_cache_valid() and cache_key in self._incompatibilites_cache:
                return self._incompatibilites_cache[cache_key]
            
            incompatibles = set()
            
            # 1. Récupérer les incompatibilités spécifiques à la zone
            zone_incompatibles = self._get_zone_specific_incompatibilities(activite_nom, zone_id)
            incompatibles.update(zone_incompatibles)
            
            # 2. Récupérer les incompatibilités globales
            global_incompatibles = self._get_global_incompatibilities(activite_nom)
            incompatibles.update(global_incompatibles)
            
            # Convertir en liste et mettre en cache
            result = list(incompatibles)
            self._incompatibilites_cache[cache_key] = result
            self._last_cache_update = datetime.now()
            
            logger.info(f"Incompatibilités trouvées pour {activite_nom} en zone {zone_id}: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des incompatibilités: {e}")
            return []
    
    def _get_zone_specific_incompatibilities(self, activite_nom: str, zone_id: int) -> Set[str]:
        """
        Récupère les incompatibilités spécifiques à une zone
        
        Args:
            activite_nom: Nom de l'activité
            zone_id: ID de la zone
            
        Returns:
            Set des activités incompatibles spécifiques à la zone
        """
        incompatibles = set()
        
        try:
            # Charger les données de la zone
            zone_data = self.data_manager.get_zone_data(zone_id)
            
            if zone_data.empty:
                logger.warning(f"Aucune donnée trouvée pour la zone {zone_id}")
                return incompatibles
            
            # Filtrer les entrées correspondant à l'activité
            activite_rows = zone_data[zone_data['travaux'].str.contains(activite_nom, case=False, na=False)]
            
            # Extraire les travaux incompatibles
            for _, row in activite_rows.iterrows():
                travaux_incomp = row.get('travaux_incompatibles', '')
                
                if pd.notna(travaux_incomp) and str(travaux_incomp).strip():
                    # Diviser la chaîne et nettoyer
                    incomp_list = str(travaux_incomp).split(',')
                    cleaned_incomp = [item.strip() for item in incomp_list if item.strip()]
                    incompatibles.update(cleaned_incomp)
                    
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des incompatibilités de zone: {e}")
            
        return incompatibles
    
    def _get_global_incompatibilities(self, activite_nom: str) -> Set[str]:
        """
        Récupère les incompatibilités globales pour une activité
        
        Args:
            activite_nom: Nom de l'activité
            
        Returns:
            Set des activités incompatibles globales
        """
        incompatibles = set()
        
        try:
            # Obtenir l'ID de l'activité
            activite_id = self.data_manager.get_activite_id_by_name(activite_nom)
            
            if not activite_id:
                logger.warning(f"ID non trouvé pour l'activité: {activite_nom}")
                return incompatibles
            
            # Vérifier si des incompatibilités globales existent
            if hasattr(self.data_manager, 'incompatibilites') and not self.data_manager.incompatibilites.empty:
                
                # Chercher les incompatibilités où cette activité est impliquée
                incomp_rows = self.data_manager.incompatibilites[
                    (self.data_manager.incompatibilites['activite1_id'] == activite_id) |
                    (self.data_manager.incompatibilites['activite2_id'] == activite_id)
                ]
                
                # Extraire les activités incompatibles
                for _, row in incomp_rows.iterrows():
                    if row['activite1_id'] == activite_id:
                        incomp_id = row['activite2_id']
                    else:
                        incomp_id = row['activite1_id']
                    
                    # Convertir l'ID en nom
                    incomp_nom = self.data_manager.get_activite_name_by_id(incomp_id)
                    if incomp_nom:
                        incompatibles.add(incomp_nom)
                        
        except Exception as e:
            logger.error(f"Erreur lors de la récupération des incompatibilités globales: {e}")
            
        return incompatibles
    
    def check_conflicts_with_existing_permis(self, zone_id: int, date_debut: str, 
                                           date_fin: str, activite_nom: str,
                                           permis_id_exclude: Optional[str] = None) -> Dict:
        """
        Vérifie les conflits avec les permis existants
        
        Args:
            zone_id: ID de la zone
            date_debut: Date de début du permis
            date_fin: Date de fin du permis
            activite_nom: Nom de l'activité
            permis_id_exclude: ID du permis à exclure de la vérification (pour modification)
            
        Returns:
            Dictionnaire avec les informations de conflit
        """
        conflicts = {
            'has_conflicts': False,
            'conflicting_permis': [],
            'incompatible_activities': []
        }
        
        try:
            # Récupérer les activités incompatibles
            incompatibles = self.get_activites_incompatibles(activite_nom, zone_id)
            
            if not incompatibles:
                return conflicts
            
            # Vérifier les permis existants dans la zone et période
            existing_permis = self.data_manager.check_existing_permis(zone_id, date_debut, date_fin)
            
            if existing_permis.empty:
                return conflicts
            
            # Filtrer le permis à exclure si spécifié
            if permis_id_exclude:
                existing_permis = existing_permis[existing_permis['id'] != permis_id_exclude]
            
            # Vérifier les conflits
            for _, permis in existing_permis.iterrows():
                permis_activite = self._get_activite_name_from_permis(permis)
                
                if permis_activite in incompatibles:
                    conflicts['has_conflicts'] = True
                    conflicts['conflicting_permis'].append({
                        'id': permis['id'],
                        'operateur': permis.get('operateur', 'N/A'),
                        'activite': permis_activite,
                        'date_debut': permis.get('date_debut', 'N/A'),
                        'date_fin': permis.get('date_fin', 'N/A')
                    })
                    
                    if permis_activite not in conflicts['incompatible_activities']:
                        conflicts['incompatible_activities'].append(permis_activite)
                        
        except Exception as e:
            logger.error(f"Erreur lors de la vérification des conflits: {e}")
            
        return conflicts
    
    def _get_activite_name_from_permis(self, permis_row) -> str:
        """
        Extrait le nom de l'activité d'une ligne de permis
        
        Args:
            permis_row: Ligne pandas du permis
            
        Returns:
            Nom de l'activité
        """
        try:
            # Si le permis stocke l'ID de l'activité
            if 'activite_id' in permis_row and pd.notna(permis_row['activite_id']):
                return self.data_manager.get_activite_name_by_id(permis_row['activite_id'])
            
            # Si le permis stocke directement le nom
            elif 'activite' in permis_row and pd.notna(permis_row['activite']):
                return permis_row['activite']

            # Format reel des fichiers de permis : colonne 'activites',
            # au pluriel, pouvant contenir plusieurs activites separees
            # par des virgules ou des points-virgules. On retient la
            # premiere, qui est l activite principale du permis.
            elif 'activites' in permis_row and pd.notna(permis_row['activites']):
                valeur = str(permis_row['activites']).replace(';', ',')
                return valeur.split(',')[0].strip()
            
            else:
                logger.warning("Impossible de déterminer l'activité du permis")
                return "Activité inconnue"
                
        except Exception as e:
            logger.error(f"Erreur lors de l'extraction du nom d'activité: {e}")
            return "Erreur"
    
    def get_compatibility_matrix(self) -> pd.DataFrame:
        """
        Génère une matrice de compatibilité entre toutes les activités
        
        Returns:
            DataFrame représentant la matrice de compatibilité
        """
        try:
            activites = self.data_manager.activites['nom'].tolist()
            
            # Créer une matrice initialisée à True (compatible)
            matrix = pd.DataFrame(True, index=activites, columns=activites)
            
            # Remplir la matrice avec les incompatibilités
            for activite in activites:
                incompatibles = self.get_activites_incompatibles(activite, 1)  # Utiliser zone 1 comme référence
                
                for incomp in incompatibles:
                    if incomp in activites:
                        matrix.loc[activite, incomp] = False
                        matrix.loc[incomp, activite] = False
            
            # La diagonale reste True (une activité est compatible avec elle-même)
            for activite in activites:
                matrix.loc[activite, activite] = True
                
            return matrix
            
        except Exception as e:
            logger.error(f"Erreur lors de la création de la matrice de compatibilité: {e}")
            return pd.DataFrame()
    
    def _is_cache_valid(self) -> bool:
        """
        Vérifie si le cache est encore valide
        
        Returns:
            True si le cache est valide, False sinon
        """
        if not self._last_cache_update:
            return False
            
        time_diff = datetime.now() - self._last_cache_update
        return time_diff.total_seconds() < (self._cache_validity_minutes * 60)
    
    def clear_cache(self):
        """
        Vide le cache des incompatibilités
        """
        self._incompatibilites_cache.clear()
        self._last_cache_update = None
        logger.info("Cache des incompatibilités vidé")
    
    def validate_permis_compatibility(self, permis_data: Dict) -> Tuple[bool, List[str]]:
        """
        Valide la compatibilité d'un permis avant création/modification
        
        Args:
            permis_data: Données du permis à valider
            
        Returns:
            Tuple (is_valid, error_messages)
        """
        errors = []
        
        try:
            zone_id = permis_data.get('zone_id')
            activite_nom = permis_data.get('activite')
            date_debut = permis_data.get('date_debut')
            date_fin = permis_data.get('date_fin')
            permis_id = permis_data.get('id')
            
            # Vérifier les paramètres requis
            if not all([zone_id, activite_nom, date_debut, date_fin]):
                errors.append("Paramètres manquants pour la validation de compatibilité")
                return False, errors
            
            # Vérifier les conflits
            conflicts = self.check_conflicts_with_existing_permis(
                zone_id, date_debut, date_fin, activite_nom, permis_id
            )
            
            if conflicts['has_conflicts']:
                for permis_conflict in conflicts['conflicting_permis']:
                    errors.append(
                        f"Conflit détecté avec le permis {permis_conflict['id']} "
                        f"({permis_conflict['operateur']}) pour l'activité "
                        f"'{permis_conflict['activite']}' du {permis_conflict['date_debut']} "
                        f"au {permis_conflict['date_fin']}"
                    )
            
        except Exception as e:
            logger.error(f"Erreur lors de la validation de compatibilité: {e}")
            errors.append(f"Erreur système lors de la validation: {str(e)}")
        
        return len(errors) == 0, errors


    def check_global_incompatibilities(self, activite_nom: str) -> List[Dict]:
        """
        Retourne les incompatibilités globales d'une activité.

        Cette méthode est l'interface attendue par le moteur
        d'évaluation des risques (RiskEvaluator) : elle convertit les
        noms d'activités incompatibles, fournis par
        _get_global_incompatibilities, en dictionnaires décrivant
        chaque incompatibilité.

        Args:
            activite_nom: Nom de l'activité à vérifier

        Returns:
            Liste de dictionnaires décrivant les incompatibilités
            globales de l'activité
        """
        return [
            {
                'activite_incompatible': nom,
                'raison': 'Incompatibilité globale prédéfinie',
                'niveau_risque': 'Élevé'
            }
            for nom in sorted(self._get_global_incompatibilities(activite_nom))
        ]

    def check_comprehensive_compatibility(self, zone_id, activite_nom, date_debut,
                                          date_fin, heure_debut='', heure_fin='') -> Dict:
        """
        Vérification complète de compatibilité d'une demande de permis.

        Compose les vérifications existantes : incompatibilités
        théoriques de l'activité dans la zone (globales et spécifiques)
        et conflits réels avec les permis déjà actifs sur la période.
        C'est le dictionnaire consommé par l'affichage du formulaire
        de permis.

        Returns:
            Dictionnaire avec le niveau de conflit global
            ('CRITIQUE', 'MODÉRÉ' ou 'AUCUN'), la possibilité
            d'autorisation et le détail des conflits
        """
        theoriques = [
            {'activite_incompatible': nom}
            for nom in self.get_activites_incompatibles(activite_nom, zone_id)
        ]
        conflits = []
        try:
            result = self.check_conflicts_with_existing_permis(
                zone_id, date_debut, date_fin, activite_nom)
            for permis in result.get('conflicting_permis', []):
                conflits.append({
                    'permis_id': str(permis.get('id', '')),
                    'activite_conflictuelle': permis.get('activite', ''),
                    'operateur': permis.get('operateur', ''),
                    'periode_existante': (
                        f"{permis.get('date_debut', '')} au "
                        f"{permis.get('date_fin', '')}"
                    ),
                    'severite': 'CRITIQUE'
                })
        except Exception as e:
            logger.error(f"Erreur vérification complète de compatibilité: {e}")

        if conflits:
            niveau = 'CRITIQUE'
        elif theoriques:
            niveau = 'MODÉRÉ'
        else:
            niveau = 'AUCUN'

        return {
            'niveau_conflit': niveau,
            'autorisation_possible': niveau != 'CRITIQUE',
            'incompatibilites_theoriques': theoriques,
            'conflits_temporels': conflits,
            'conflits_spatiaux': []
        }
