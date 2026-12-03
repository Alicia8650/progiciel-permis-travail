# core/risk_evaluator.py
"""
Module d'évaluation des risques pour le progiciel de gestion des permis de travail.
Évalue les risques associés aux activités et zones de travail.
"""

from typing import Union, Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime, date

try:
    from .data_manager import DataManager, DataManagerError
    from .compatibility import CompatibilityManager
except ImportError:
    try:
        from data_manager import DataManager, DataManagerError
        from compatibility import CompatibilityManager
    except ImportError as e:
        print(f"ATTENTION: Imports manquants dans risk_evaluator: {e}")
        DataManager = None
        CompatibilityManager = None
        DataManagerError = Exception

class RiskEvaluator:
    """
    Évaluateur de risques pour les permis de travail.
    """
    
    def __init__(self, data_manager: Optional[DataManager] = None):
        """Initialise l'évaluateur de risques."""
        self.data_manager = data_manager
        self.compatibility_manager = CompatibilityManager(data_manager) if CompatibilityManager else None
        self.logger = logging.getLogger(__name__)
        
        self.risk_levels = {
            'Très faible': 1,
            'Faible': 2,
            'Moyen': 3,
            'Élevé': 4,
            'Très élevé': 5,
            'Critique': 6
        }

    def evaluate_complete_risks(self, zone_id: Union[int, str], activite_nom: str) -> Dict:
        """Évalue complètement les risques pour une activité dans une zone."""
        try:
            risk_evaluation = {
                'zone_id': zone_id,
                'activite_nom': activite_nom,
                'niveau_risque_global': 'Moyen',
                'score_risque': 3,
                'facteurs_risque': {},
                'recommandations': [],
                'incompatibilites': [],
                'mesures_securite': [],
                'validation': True,
                'timestamp': datetime.now().isoformat()
            }
            
            # Évaluer le risque de l'activité
            activite_risk = self._evaluate_activity_risk(activite_nom)
            risk_evaluation['facteurs_risque']['activite'] = activite_risk
            
            # Évaluer le risque de la zone
            zone_risk = self._evaluate_zone_risk(zone_id)
            risk_evaluation['facteurs_risque']['zone'] = zone_risk
            
            # Vérifier les incompatibilités
            incompatibilities = self._check_incompatibilities(zone_id, activite_nom)
            risk_evaluation['incompatibilites'] = incompatibilities
            
            # Calculer le score global
            global_score = self._calculate_global_risk_score(
                activite_risk, zone_risk, incompatibilities
            )
            risk_evaluation['score_risque'] = global_score
            risk_evaluation['niveau_risque_global'] = self._score_to_level(global_score)
            
            # Générer les recommandations
            recommendations = self._generate_recommendations(
                activite_risk, zone_risk, incompatibilities, global_score
            )
            risk_evaluation['recommandations'] = recommendations
            
            # Définir les mesures de sécurité
            safety_measures = self._get_safety_measures(activite_nom, zone_id, global_score)
            risk_evaluation['mesures_securite'] = safety_measures
            
            # Déterminer la validation
            risk_evaluation['validation'] = global_score <= 4
            
            return risk_evaluation
            
        except Exception as e:
            self.logger.error(f"Erreur évaluation risques: {e}")
            return self._get_fallback_evaluation(zone_id, activite_nom, str(e))

    def _evaluate_activity_risk(self, activite_nom: str) -> Dict:
        """Évalue le risque d'une activité."""
        try:
            if not self.data_manager:
                return {'niveau': 'Moyen', 'score': 3, 'source': 'default'}
            
            activites = self.data_manager.get_activites()
            if not activites:
                return {'niveau': 'Moyen', 'score': 3, 'source': 'no_data'}
            
            # Rechercher l'activité
            activite_data = None
            for activite in activites:
                if activite.get('nom', '').lower() == activite_nom.lower():
                    activite_data = activite
                    break
            
            if activite_data:
                niveau_risque = activite_data.get('niveau_risque', 'Moyen')
                score = self.risk_levels.get(niveau_risque, 3)
                return {
                    'niveau': niveau_risque,
                    'score': score,
                    'source': 'database',
                    'description': activite_data.get('description', '')
                }
            else:
                return {'niveau': 'Moyen', 'score': 3, 'source': 'unknown_activity'}
                
        except Exception as e:
            self.logger.error(f"Erreur évaluation activité: {e}")
            return {'niveau': 'Moyen', 'score': 3, 'source': 'error'}

    def _evaluate_zone_risk(self, zone_id: Union[int, str]) -> Dict:
        """Évalue le risque d'une zone."""
        try:
            if not self.data_manager:
                return {'niveau': 'Standard', 'score': 2, 'source': 'default'}
            
            zones = self.data_manager.get_zones()
            if not zones:
                return {'niveau': 'Standard', 'score': 2, 'source': 'no_data'}
            
            # Rechercher la zone
            zone_data = None
            for zone in zones:
                if str(zone.get('id', '')) == str(zone_id):
                    zone_data = zone
                    break
            
            if zone_data:
                niveau_securite = zone_data.get('niveau_securite', 'Standard')
                security_to_risk = {
                    'Faible': 4,
                    'Standard': 2,
                    'Élevé': 1,
                    'Très élevé': 1
                }
                score = security_to_risk.get(niveau_securite, 2)
                
                return {
                    'niveau': niveau_securite,
                    'score': score,
                    'source': 'database',
                    'description': zone_data.get('description', '')
                }
            else:
                return {'niveau': 'Standard', 'score': 2, 'source': 'unknown_zone'}
                
        except Exception as e:
            self.logger.error(f"Erreur évaluation zone: {e}")
            return {'niveau': 'Standard', 'score': 2, 'source': 'error'}

    def _check_incompatibilities(self, zone_id: Union[int, str], activite_nom: str) -> List[Dict]:
        """Vérifie les incompatibilités."""
        try:
            if not self.compatibility_manager:
                return []
            
            # Vérifier les incompatibilités globales
            global_incompats = self.compatibility_manager.check_global_incompatibilities(activite_nom)
            
            # Combiner les incompatibilités
            all_incompats = []
            
            for incompat in global_incompats:
                all_incompats.append({
                    'type': 'global',
                    'activite_incompatible': incompat.get('activite_incompatible', ''),
                    'raison': incompat.get('raison', ''),
                    'niveau_risque': 'Élevé'
                })
            
            return all_incompats
            
        except Exception as e:
            self.logger.error(f"Erreur vérification incompatibilités: {e}")
            return []

    def _calculate_global_risk_score(self, activite_risk: Dict, zone_risk: Dict, incompatibilities: List) -> int:
        """Calcule le score de risque global."""
        try:
            # Score de base
            base_score = (activite_risk.get('score', 3) + zone_risk.get('score', 2)) / 2
            
            # Majoration pour incompatibilités
            incompat_bonus = len(incompatibilities) * 1.5
            
            # Score final
            final_score = base_score + incompat_bonus
            
            # Limiter entre 1 et 6
            return max(1, min(6, int(round(final_score))))
            
        except Exception as e:
            self.logger.error(f"Erreur calcul score global: {e}")
            return 3

    def _score_to_level(self, score: int) -> str:
        """Convertit un score en niveau de risque."""
        level_mapping = {
            1: 'Très faible',
            2: 'Faible', 
            3: 'Moyen',
            4: 'Élevé',
            5: 'Très élevé',
            6: 'Critique'
        }
        return level_mapping.get(score, 'Moyen')

    def _generate_recommendations(self, activite_risk: Dict, zone_risk: Dict, 
                                 incompatibilities: List, global_score: int) -> List[str]:
        """Génère les recommandations de sécurité."""
        recommendations = []
        
        try:
            # Recommandations basées sur le score global
            if global_score >= 5:
                recommendations.append("⚠️ RISQUE CRITIQUE: Révision complète du permis requise")
                recommendations.append("Supervision renforcée obligatoire")
            elif global_score >= 4:
                recommendations.append("⚠️ RISQUE ÉLEVÉ: Mesures de sécurité supplémentaires requises")
            elif global_score >= 3:
                recommendations.append("ℹ️ RISQUE MODÉRÉ: Respecter les consignes standard")
            
            # Recommandations spécifiques aux incompatibilités
            if incompatibilities:
                recommendations.append(f"🚫 {len(incompatibilities)} incompatibilité(s) détectée(s)")
                recommendations.append("Vérifier la planification des activités simultanées")
            
            # Recommandations par activité
            if activite_risk.get('score', 0) >= 4:
                recommendations.append("🛡️ Formation spécialisée requise pour cette activité")
            
            # Recommandations par zone
            if zone_risk.get('score', 0) >= 3:
                recommendations.append("🏗️ Attention particulière requise pour cette zone")
            
            # Recommandations par défaut si liste vide
            if not recommendations:
                recommendations.append("✅ Respecter les consignes de sécurité standard")
            
            return recommendations
            
        except Exception as e:
            self.logger.error(f"Erreur génération recommandations: {e}")
            return ["⚠️ Erreur génération recommandations - Contactez l'administrateur"]

    def _get_safety_measures(self, activite_nom: str, zone_id: Union[int, str], score: int) -> List[str]:
        """Définit les mesures de sécurité requises."""
        measures = []
        
        try:
            # Mesures de base
            measures.append("Port des EPI obligatoire")
            measures.append("Respect des consignes de sécurité")
            
            # Mesures selon le score de risque
            if score >= 5:
                measures.extend([
                    "Supervision permanente requise",
                    "Plan d'urgence activé",
                    "Communication radio obligatoire"
                ])
            elif score >= 4:
                measures.extend([
                    "Supervision renforcée",
                    "Vérification des équipements avant début"
                ])
            elif score >= 3:
                measures.append("Briefing sécurité obligatoire")
            
            # Mesures spécifiques par activité
            activite_lower = activite_nom.lower()
            if 'soudure' in activite_lower:
                measures.append("Extincteur à proximité immédiate")
            if 'électrique' in activite_lower or 'électricité' in activite_lower:
                measures.append("Consignation électrique vérifiée")
            if 'hauteur' in activite_lower:
                measures.append("Harnais de sécurité obligatoire")
            
            return measures
            
        except Exception as e:
            self.logger.error(f"Erreur définition mesures sécurité: {e}")
            return ["Port des EPI obligatoire", "Respect des consignes de sécurité"]

    def _get_fallback_evaluation(self, zone_id: Union[int, str], activite_nom: str, error: str) -> Dict:
        """Retourne une évaluation par défaut en cas d'erreur."""
        return {
            'zone_id': zone_id,
            'activite_nom': activite_nom,
            'niveau_risque_global': 'Moyen',
            'score_risque': 3,
            'facteurs_risque': {
                'activite': {'niveau': 'Moyen', 'score': 3, 'source': 'fallback'},
                'zone': {'niveau': 'Standard', 'score': 2, 'source': 'fallback'}
            },
            'recommandations': [
                "⚠️ Évaluation par défaut appliquée",
                "Vérification manuelle recommandée",
                f"Erreur: {error}"
            ],
            'incompatibilites': [],
            'mesures_securite': [
                "Port des EPI obligatoire",
                "Respect des consignes de sécurité",
                "Supervision recommandée"
            ],
            'validation': False,
            'timestamp': datetime.now().isoformat(),
            'error': error
        }

    def validate_permis_risks(self, permis_data: Dict) -> Tuple[bool, List[str]]:
        """Valide les risques d'un permis complet."""
        try:
            errors = []
            
            # Vérifier les champs requis
            required_fields = ['zone_id', 'activite']
            for field in required_fields:
                if field not in permis_data or not permis_data[field]:
                    errors.append(f"Champ requis manquant: {field}")
            
            if errors:
                return False, errors
            
            # Évaluer les risques
            evaluation = self.evaluate_complete_risks(
                permis_data['zone_id'], 
                permis_data['activite']
            )
            
            # Vérifier le niveau de risque
            if evaluation['score_risque'] >= 6:
                errors.append("Niveau de risque critique - Permis non autorisé")
            elif evaluation['score_risque'] >= 5:
                errors.append("Niveau de risque très élevé - Validation supplémentaire requise")
            
            # Vérifier les incompatibilités critiques
            if evaluation['incompatibilites']:
                for incompat in evaluation['incompatibilites']:
                    if incompat.get('niveau_risque') == 'Critique':
                        errors.append(f"Incompatibilité critique: {incompat.get('raison', 'Non spécifiée')}")
            
            return len(errors) == 0, errors
            
        except Exception as e:
            self.logger.error(f"Erreur validation permis: {e}")
            return False, [f"Erreur validation: {e}"]